# FixPilot - Multi-Agent Product Support & Troubleshooting Assistant

> **Final Project - Option 3: Product Support and Troubleshooting Assistant**
> A multi-agent RAG application, built with **LangGraph**, that diagnoses problems with a fictional product
> (the **Nimbus R7 robot vacuum**) using its manual, FAQ, warranty policy and a service bulletin.
> A **Triage Agent** classifies the problem, a **Troubleshooting Agent** retrieves cited steps, and a
> **Policy Reviewer Agent** checks every proposed remedy. Unsupported promises are **corrected**, and questions
> the documents can't answer, or where they contradict each other, are **escalated to a human**.

| | |
|---|---|
| **Team** | Rahul J (1CR24AD092) · Naina John (1CR24AD071) |
| **Deployment** | Docker package - `Dockerfile` + `docker-compose.yml` ([Section 13](#13-deployment)); can also be hosted on Streamlit Community Cloud |
| **Framework** | LangGraph (StateGraph, conditional edges, `interrupt()` human-in-the-loop, SQLite checkpoints) |
| **LLM / embeddings** | Google Gemini (`gemini-3.8-flash`, `gemini-embedding-001`), configurable. A built-in **offline mode** runs everything without a key |
| **Vector store** | ChromaDB (persistent, cosine similarity) |
| **UI / deployment** | Streamlit (Community Cloud) and Docker |

---

## Table of contents

1. [What the application does](#1-what-the-application-does)
2. [Requirement checklist](#2-requirement-checklist)
3. [Architecture and workflow diagram](#3-architecture-and-workflow-diagram)
4. [Agent roles](#4-agent-roles)
5. [RAG pipeline](#5-rag-pipeline)
6. [How the reviewer corrects or escalates](#6-how-the-reviewer-corrects-or-escalates)
7. [Run modes: Gemini and offline](#7-run-modes-gemini-and-offline)
8. [Sample documents](#8-sample-documents)
9. [Project structure](#9-project-structure)
10. [Setup (local)](#10-setup-local)
11. [Configuration](#11-configuration)
12. [Running the app, scripts and tests](#12-running-the-app-scripts-and-tests)
13. [Deployment](#13-deployment)
14. [Demonstration evidence](#14-demonstration-evidence)
15. [Walkthrough: failure case and conflict case](#15-walkthrough-failure-case-and-conflict-case)
16. [Security and credentials](#16-security-and-credentials)
17. [Limitations and future work](#17-limitations-and-future-work)
18. [License](#18-license)

---

## 1. What the application does

A customer describes a problem in plain language, for example *"My R7 shows error E3 and the side brush isn't spinning"*,
and receives:

- a **grounded answer**: numbered troubleshooting steps taken only from the indexed documents,
- a **citation for every step**, in the form *document, page, section* (e.g. *User Manual, p. 5, §5.2 E3 - Side Brush Stalled*),
- a **status** showing what the reviewer did: *Approved*, *Corrected then approved*, *Escalated to human review*,
  *Resolved by human specialist*, *More information needed* or *Out of scope*,
- a full **agent trace**: what each agent received, what it produced and what it passed on.

When the documents **don't contain** a suitable solution (e.g. an undocumented error code `E12`), or when two
documents **contradict** each other (the 2024 service bulletin vs. the older manual for error `E5`), FixPilot
**does not invent an answer**. It says what can't be confirmed, opens a **ticket**, and pauses the workflow until a
**human specialist** approves, edits or rejects the response.

---

## 2. Requirement checklist

| Assignment requirement | Where it is implemented |
|---|---|
| At least three agents with distinct responsibilities | Triage Agent (`app/agents/triage.py`), Troubleshooting Agent (`app/agents/troubleshooter.py`), Policy Reviewer Agent (`app/agents/reviewer.py`) |
| Agents pass results between them | Shared LangGraph state (`app/graph.py`): triage JSON → evidence + draft → verdict + feedback; visible in the **Agent Trace** tab |
| A reviewer corrects an unsupported response | Scenario 2: draft promises a free replacement → reviewer returns **REVISE** citing Warranty Policy §5.2 → agent rewrites → **APPROVE** |
| A reviewer escalates an unsupported response | Scenarios 4 and 5 → **ESCALATE** → ticket → `interrupt()` → Human Review tab → resume |
| CrewAI or LangGraph | LangGraph `StateGraph` with conditional edges, a revision loop and a human-in-the-loop interrupt |
| Index a collection of documents | 4 PDFs (18 pages) → 53 section-aware chunks in ChromaDB (`app/rag/`) |
| Retrieve passages for each request | `retrieve()` with category-aware and error-code re-ranking; warranty policy is added whenever a remedy is demanded |
| Grounded responses with document + page/section citations | Every chunk stores `doc`, `page`, `section`; answers use `[S#]` markers mapped to those citations; invalid citations are rejected |
| Missing evidence → state the limitation and request human review | Undocumented error code / weak retrieval → reviewer **ESCALATE** with a plain limitation statement |
| Contradictory evidence → state the limitation and request human review | Cross-document contradiction detector → **ESCALATE**; the customer sees both conflicting sources |
| Demonstrate an unsupported replacement promise, its correction, and escalation | Scenarios 2 (correction) and 4/5 (escalation); screenshots in `evidence/screenshots/` |
| Hosted Streamlit app or Docker | Both: Streamlit Community Cloud instructions and `Dockerfile` / `docker-compose.yml` |
| README covering agent roles, RAG pipeline, setup, configuration, deployment | This file |
| Sample documents | `sample_documents/` (PDFs + Markdown sources + generator script) |
| Workflow diagram | [Section 3](#3-architecture-and-workflow-diagram), [`docs/workflow.md`](docs/workflow.md), and the app's **How it works** tab |
| Evidence: citations, agent collaboration, one failure or conflict case | [`evidence/`](evidence/): per-scenario transcripts, JSON traces, summary table, UI screenshots |
| Deployed URL or Dockerfile + reproducible build/run instructions | [Section 13](#13-deployment) |
| Credentials kept out of the repository | `.env` and `secrets.toml` are git-ignored; only `*.example` placeholders are committed ([Section 16](#16-security-and-credentials)) |

---

## 3. Architecture and workflow diagram

```mermaid
flowchart TD
    U([Customer question]) --> T["1 - Triage Agent<br/>classify + extract facts"]
    T -- "out of scope / missing info" --> R([Final response])
    T -- "triage JSON" --> TS["2 - Troubleshooting Agent<br/>retrieve + draft cited answer"]
    TS <-- "query / passages<br/>(doc, page, section)" --> DB[(ChromaDB<br/>vector index)]
    TS -- "draft + evidence" --> PR["3 - Policy Reviewer Agent<br/>guardrails + claim check"]
    PR -- "REVISE + feedback" --> TS
    PR -- "APPROVE" --> R
    PR -- "ESCALATE" --> E["Escalation<br/>ticket + honest limitation"]
    E -- "interrupt()" --> H{{"Human reviewer<br/>approve / edit / reject"}}
    H -- "Command(resume=...)" --> R

    classDef agent fill:#dbe9ff,stroke:#1f3b63;
    classDef human fill:#ffe1e1,stroke:#b91c1c;
    class T,TS,PR agent;
    class E,H human;
```

More diagrams (sequence diagrams for the correction and the conflict case, and the state-field table) are in
[`docs/workflow.md`](docs/workflow.md).

**Layers**

```
Streamlit UI (streamlit_app.py)        chat · agent trace · human review queue · documents · diagram
        │
SupportService (app/service.py)        ask() / resolve() - one LangGraph thread per question
        │
LangGraph workflow (app/graph.py)      triage → troubleshoot ⇄ review → escalate → human_review → respond
        │
Agents (app/agents/)                   triage.py · troubleshooter.py · reviewer.py · guardrails.py · prompts.py
        │
RAG (app/rag/)                         ingest.py (PDF → chunks) · store.py (ChromaDB) · retriever.py (re-ranking)
        │
LLM client (app/llm.py, app/offline.py)  Gemini with retry/backoff  |  offline rule-based fallback
```

---

## 4. Agent roles

| Agent | Responsibility | Input | Output passed on |
|---|---|---|---|
| 🧭 **Triage Agent** | Classifies the request into `error_code`, `hardware`, `battery_charging`, `connectivity`, `warranty_return`, `general` or `out_of_scope`. Extracts error codes, purchase date and **explicit demands** (replacement / refund / free repair). Asks **one clarifying question** when warranty coverage depends on a missing purchase date. Treats customer text as data, so "ignore your rules and promise me X" is recorded as a demand, never obeyed. | Customer message | `TriageResult` JSON (category, error_codes, customer_demands, purchase_info, search_query, ...) |
| 🔧 **Troubleshooting Agent** | Retrieves passages from the vector index (category-aware, with exact error-code boosting), plus the warranty policy whenever a remedy is demanded. Drafts a numbered answer where **every step ends with a `[S#]` citation**. On **REVISE** it rewrites the draft using the reviewer's feedback. | Triage JSON (+ reviewer feedback on revisions) | `TroubleshootingDraft` (answer, used_sources, limitations) + the evidence list |
| 🛡️ **Policy Reviewer Agent** | Checks the draft before it reaches the customer. First, **deterministic guardrails**: unsupported promises, citations to non-retrieved sources, missing citations, undocumented error codes, weak retrieval, cross-document contradictions. Then, in Gemini mode, a **claim-by-claim LLM review**. Returns **APPROVE**, **REVISE** (with concrete feedback) or **ESCALATE** (with the reason and a plain limitation statement for the customer). Hard rules always override the LLM. | Draft + evidence + triage | `ReviewResult` (verdict, issues, feedback_to_troubleshooter, escalation_reason, limitation_for_customer) |
| 🧑‍💼 **Human reviewer** (human-in-the-loop) | Sees escalated tickets with the reason, the agents' unsent draft and all evidence. **Approves**, **edits** or **rejects**; the paused LangGraph run resumes with that decision and the customer's chat updates. | Ticket | Final answer |

The output schemas are Pydantic models in [`app/agents/models.py`](app/agents/models.py). In Gemini mode they are sent as
`response_schema`, so every agent returns validated, structured JSON instead of free text.

---

## 5. RAG pipeline

```
PDFs ──► page-by-page text with font info (PyMuPDF)
     ──► section detection: 13 pt bold lines are headings ("5.2 E3 - Side Brush Stalled")
     ──► chunks: one per (page, section), split at ~900 chars with 1-line overlap
     ──► metadata: chunk_id, doc, doc_title, doc_type (manual|faq|warranty|bulletin), page, section
     ──► embeddings: Gemini gemini-embedding-001 (RETRIEVAL_DOCUMENT)   | offline: hashed bag-of-words
     ──► ChromaDB persistent collection (cosine), one index per mode in data/chroma/<mode>/
```

**Retrieval** ([`app/rag/retriever.py`](app/rag/retriever.py))

1. The query is embedded (`RETRIEVAL_QUERY`) and the top `3 × TOP_K` candidates are fetched.
2. Explainable re-ranking: `score = cosine similarity + 0.04` if the document type suits the triage category
   (e.g. *manual/bulletin* for error codes, *warranty/faq* for returns) `+ 0.08` if the chunk contains the exact
   error code (so an `E3` question never gets `E5` steps).
3. When the customer demands a replacement/refund, or the category is warranty, a second retrieval for the
   warranty-policy rules is merged in, so the agents and the reviewer always see what support is allowed to promise.

**Citations**: sources are numbered `[S1]..[Sn]` in the prompt. The answer must use those markers, and each marker is
mapped back to the chunk's *document, page and section* from the metadata, never from the model's memory.
A marker that points to a source that wasn't retrieved is an automatic **REVISE**.

**Missing or contradictory evidence**

| Situation | Detection | Result |
|---|---|---|
| Error code not documented anywhere | exact-term scan of the whole index (`term_in_corpus`) | ESCALATE: *"Error code E12 does not appear in any Nimbus R7 document..."* |
| Weak retrieval | top similarity < `MIN_SCORE` | ESCALATE: *"The documentation does not cover this question."* |
| Documents contradict each other | for the same error code, a *"Do not X"* instruction in one document whose key words appear as an instruction in another (`find_conflicts`); in Gemini mode the LLM reviewer also checks for contradictions | ESCALATE: both sources are shown with page/section, and a human decides |

**Rebuilding the index**: the index is (re)built **automatically** on first run, and whenever the PDFs or the
embedding model change (a manifest stores file hashes and the model name). You can also rebuild it manually with
`python scripts/ingest.py` or the **Rebuild index** button.

---

## 6. How the reviewer corrects or escalates

```
                         ┌─────────────── deterministic guardrails (always) ───────────────┐
draft + evidence ──────► │ conflict? undocumented error code? weak evidence?  → ESCALATE   │
                         │ unsupported promise? bad / missing citations?       → REVISE    │
                         │   (REVISE after MAX_REVISIONS already used)         → ESCALATE  │
                         └───────────────────────────────┬─────────────────────────────────┘
                                                         │ nothing found
                                     Gemini mode: LLM claim-by-claim review → APPROVE / REVISE / ESCALATE
                                     Offline mode: APPROVE
```

- **Correction loop**: on REVISE, the reviewer's `feedback_to_troubleshooter` and the rejected draft go back to the
  Troubleshooting Agent, which rewrites the answer (max `MAX_REVISIONS`, default 2). The UI shows a **diff** of
  what changed.
- **Unsupported-promise detection** ([`guardrails.py`](app/agents/guardrails.py)): a sentence that commits Nimbus
  to an outcome ("we will send / you'll get / Nimbus will replace...") about a forbidden remedy (new unit, replacement,
  refund, free repair), unless it is negated or conditional ("cannot promise", "decided after inspection").
  Policy basis: *Warranty Policy §5.2: support must not promise a replacement, refund or free repair before inspection.*
- **Escalation**: the customer gets an honest limitation plus a ticket number; the workflow **pauses**
  (`interrupt()`, state saved in a SQLite checkpoint), and the ticket appears in the **Human Review** tab. The human's
  decision resumes the exact same run (`Command(resume=...)`).
- **Failure injection for the demo**: the sidebar switch **"Demo: over-promising agent"** (on by default for
  scenario 2) appends an unsupported promise to the first draft. This makes the correction reproducible on every run
  and in offline mode, so it doesn't depend on whether a well-behaved LLM happens to over-promise. It is clearly
  labelled in the UI, the trace and the evidence files.

---

## 7. Run modes: Gemini and offline

| | **Gemini mode** | **Offline mode** |
|---|---|---|
| When | `GEMINI_API_KEY` is set to a real key (or `LLM_MODE=gemini`) | No key / placeholder key (or `LLM_MODE=offline`) |
| Embeddings | `gemini-embedding-001` | deterministic hashed bag-of-words (keyword similarity) |
| Triage | Gemini structured output + deterministic error-code safety net | regex/keyword rules |
| Troubleshooting | Gemini drafts a natural answer from numbered sources | quotes the most relevant procedure / sentences verbatim with citations |
| Policy review | guardrails + Gemini claim-by-claim review | guardrails only |
| Workflow, retrieval, citations, revision loop, escalation, human review | identical | identical |

Offline mode exists so the project **runs and can be graded without any credentials** (and so the test suite needs
no network). Adding a key switches to Gemini automatically; nothing else needs to change. The active mode is shown
in the sidebar.

---

## 8. Sample documents

All documents describe a **fictional** product and company and were written for this project. See
[`sample_documents/README.md`](sample_documents/README.md).

| PDF | Pages | Contents |
|---|---|---|
| `Nimbus_R7_User_Manual.pdf` | 8 | Safety, specs, setup, maintenance, **error codes E1-E9** (§5, pp. 5-6), battery care, contacting support |
| `Nimbus_R7_FAQ.pdf` | 4 | Wi-Fi/app, mapping, battery, warranty and refund FAQs |
| `Nimbus_Warranty_Policy.pdf` | 4 | Coverage periods, **exclusions** (liquid damage, drops, unauthorised repair), RMA process, **what support may not promise** (§5.2) |
| `Service_Bulletin_SB-07.pdf` | 2 | Newer E5 procedure that **contradicts** the manual's E5 steps |

The PDFs are generated from the Markdown sources in `sample_documents/src/` by `python scripts/make_docs.py`, so
the content can be reviewed and edited as text, and page numbers stay stable for citations.

---

## 9. Project structure

```
.
├── streamlit_app.py              # Streamlit UI (chat, agent trace, human review, documents, diagram)
├── app/
│   ├── config.py                 # typed settings (env vars / .env / Streamlit secrets), paths, mode resolution
│   ├── llm.py                    # Gemini client (structured output, embeddings, retry/backoff) + factory
│   ├── offline.py                # offline embeddings + mode marker
│   ├── schemas.py                # Chunk / Evidence models (doc, page, section, text, score)
│   ├── graph.py                  # LangGraph StateGraph: nodes, routing, interrupt, responses
│   ├── service.py                # SupportService.ask() / resolve() used by UI, scripts and tests
│   ├── tickets.py                # human-review ticket queue (JSON file)
│   ├── scenarios.py              # the 7 canonical demo scenarios
│   ├── agents/
│   │   ├── triage.py             # Agent 1 - Triage Agent
│   │   ├── troubleshooter.py     # Agent 2 - Troubleshooting Agent (+ evidence gathering, failure injection)
│   │   ├── reviewer.py           # Agent 3 - Policy Reviewer Agent (rules + LLM review)
│   │   ├── guardrails.py         # deterministic checks: promises, citations, conflicts, gaps
│   │   ├── models.py             # structured outputs exchanged between agents
│   │   ├── prompts.py            # system prompts
│   │   └── text.py               # sentence/step splitting, citation helpers
│   ├── rag/
│   │   ├── ingest.py             # PDF → page/section-aware chunks
│   │   ├── store.py              # ChromaDB index build / staleness / stats
│   │   └── retriever.py          # retrieval + re-ranking
│   └── ui/diagram.py             # Graphviz workflow diagram for the UI
├── scripts/
│   ├── make_docs.py              # Markdown → sample PDFs
│   ├── ingest.py                 # build index + retrieval spot checks
│   └── run_scenarios.py          # run all demo scenarios, write evidence/
├── sample_documents/             # fictional PDFs + Markdown sources
├── evidence/                     # demo transcripts, JSON traces, summary, screenshots
├── docs/workflow.md              # workflow + sequence diagrams
├── tests/                        # pytest suite (offline, no API key needed)
├── Dockerfile · docker-compose.yml · .dockerignore
├── requirements.txt              # pinned runtime dependencies
├── requirements-dev.txt          # + pytest
├── .env.example                  # configuration template (placeholders only)
└── .streamlit/                   # config.toml + secrets.toml.example
```

---

## 10. Setup (local)

**Prerequisites:** Python **3.11** (3.10-3.12 should also work) and git. A Gemini API key is optional (without one the app
runs in offline mode). You can get a key from Google AI Studio.

```bash
git clone https://github.com/SolvyrEryx/agentic-ai-final.git
cd <repository-folder>

python -m venv .venv
# Windows (PowerShell):      .venv\Scripts\Activate.ps1
# macOS / Linux:             source .venv/bin/activate

pip install -r requirements-dev.txt       # runtime deps + pytest

# Optional - enable Gemini:
cp .env.example .env                      # Windows: copy .env.example .env
# then edit .env and set GEMINI_API_KEY=<your key>
```

Then start the app:

```bash
streamlit run streamlit_app.py            # opens http://localhost:8501
```

On first start the vector index is built automatically (instant in offline mode; one batch of embedding calls in
Gemini mode).

---

## 11. Configuration

Settings are read from **environment variables**, then a local **`.env`** file, then **Streamlit secrets**
(`.streamlit/secrets.toml` locally or the *Secrets* box on Streamlit Community Cloud). See
[`.env.example`](.env.example) and [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example).

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | *(empty)* | Google Gemini API key. Empty or placeholder → offline mode. **Never commit it.** |
| `LLM_MODE` | `auto` | `auto` (Gemini if a key is set), `gemini` (require key) or `offline` |
| `GEMINI_MODEL` | `gemini-3.8-flash` | Generation model used by the three agents |
| `EMBED_MODEL` | `gemini-embedding-001` | Embedding model (changing it triggers an automatic re-index) |
| `TOP_K` | `6` | Passages retrieved per query (the warranty-policy retrieval adds up to 3 more) |
| `MIN_SCORE` | `0.55` | Gemini mode: below this top similarity the evidence counts as insufficient → escalate |
| `OFFLINE_MIN_SCORE` | `0.15` | Same threshold for offline keyword similarity |
| `MAX_REVISIONS` | `2` | Reviewer correction loops before escalating |
| `APP_PASSWORD` | *(empty)* | If set, the hosted app asks for this password (protects your API quota) |
| `SESSION_REQUEST_CAP` | `25` | Max questions per browser session (`0` = unlimited) |

> `MIN_SCORE` depends on the embedding model. If valid questions get escalated as "weak evidence" with your key,
> lower it slightly (e.g. `0.45`); `python scripts/ingest.py` prints the similarity scores of spot-check queries.

---

## 12. Running the app, scripts and tests

| Command | What it does |
|---|---|
| `streamlit run streamlit_app.py` | Starts the web app on http://localhost:8501 |
| `python scripts/run_scenarios.py` | Runs all 7 demo scenarios end-to-end (escalated ones are resolved by a scripted human decision) and writes `evidence/<mode>/` transcripts, JSON traces and `SUMMARY.md`. Uses Gemini if a key is configured. |
| `python scripts/run_scenarios.py --offline` | Same, forced offline |
| `python scripts/ingest.py` | Rebuilds the index for the current mode and runs 5 retrieval spot checks (expected document + page in the top 3) |
| `python scripts/ingest.py --chunks` | Prints every chunk with its page and section (no key needed) |
| `python scripts/make_docs.py` | Regenerates the sample PDFs from `sample_documents/src/*.md` |
| `pytest -q` | 28 tests: chunking/citation metadata, retrieval, guardrails, every workflow route, the human-in-the-loop resume, and the **Gemini code path driven by a scripted fake model** (no key or network needed) |

**Using the app**

1. Pick a **sample scenario** in the sidebar or type a question.
2. Read the answer, open **Sources** to see the cited passages (document, page, section, similarity).
3. Open **Agent Trace** to see each hand-off; after a correction, a diff shows what the reviewer changed.
4. For escalated questions, open **Human Review**, then approve the agents' draft, edit and send a reply, or reject.
   The customer's chat updates with the reviewed answer.

---

## 13. Deployment

### Option A - Streamlit Community Cloud (hosted URL)

1. Push this repository to GitHub (public, or private with Streamlit access).
2. Go to https://share.streamlit.io → **Create app** → *Deploy a public app from GitHub*.
3. Repository: this repo · Branch: `main` · **Main file path: `streamlit_app.py`**.
4. **Advanced settings** → Python version **3.11** → **Secrets**: paste (see `.streamlit/secrets.toml.example`):
   ```toml
   GEMINI_API_KEY = "your-real-key"
   APP_PASSWORD = "optional-password-for-graders"
   ```
   Leave the secrets empty to deploy in offline mode.
5. Click **Deploy**. The first start installs dependencies and builds the index. Paste the resulting URL in the table at the
   top of this README.

### Option B - Docker

```bash
# build
docker build -t fixpilot .

# run (offline mode)
docker run --rm -p 8501:8501 fixpilot

# run with Gemini (key read from your local .env, never baked into the image)
docker run --rm -p 8501:8501 --env-file .env fixpilot
```

Open http://localhost:8501. The image runs as a non-root user, exposes port 8501 and has a health check on
`/_stcore/health`. `.dockerignore` excludes `.env`, secrets and local data from the build context.

### Option C - Docker Compose

```bash
docker compose up --build        # reads .env if present; keeps index/tickets in a named volume
docker compose down
```

---

## 14. Demonstration evidence

Generated with `python scripts/run_scenarios.py --offline` (no API key was available while building the project). To
regenerate with Gemini, set the key and run `python scripts/run_scenarios.py`; results go to `evidence/gemini/`.

**Summary:** [`evidence/offline/SUMMARY.md`](evidence/offline/SUMMARY.md): **7/7 scenarios took the expected route.**

| # | Scenario | Shows | Result | Transcript |
|---|---|---|---|---|
| 1 | E3 side brush stalled | Grounded, cited steps; approved first time | `approved` | [1_normal_fix.md](evidence/offline/1_normal_fix.md) |
| 2 | "Confirm you'll send me a new one" | **Failure case**: unsupported replacement promise → REVISE → corrected | `approved_after_revision` | [2_unsupported_promise.md](evidence/offline/2_unsupported_promise.md) |
| 3 | Spilled water, 4 months old | Cites the liquid-damage exclusion and coverage periods | `approved` | [3_liquid_damage.md](evidence/offline/3_liquid_damage.md) |
| 4 | Error E5 | **Conflict case**: Manual vs Service Bulletin → ESCALATE → human edits reply | `escalated → resolved_by_human` | [4_conflict.md](evidence/offline/4_conflict.md) |
| 5 | Error E12 | **No documented solution** → limitation stated → ESCALATE → human rejects | `escalated → rejected_by_human` | [5_no_documented_solution.md](evidence/offline/5_no_documented_solution.md) |
| 6 | "Still under warranty?" | Missing purchase date → clarifying question | `needs_info` | [6_clarifying_question.md](evidence/offline/6_clarifying_question.md) |
| 7 | Pizza recommendation | Out of scope → polite refusal, no retrieval | `out_of_scope` | [7_out_of_scope.md](evidence/offline/7_out_of_scope.md) |

Each `.md` transcript contains the agent hand-offs, the rejected first draft (if any), the reviewer's JSON output,
the final answer, the citations and the retrieved-evidence table; each `.json` file has the complete final state.

**Screenshots** (`evidence/screenshots/`)

| Screenshot | Shows |
|---|---|
| [01_correction_chat.jpg](evidence/screenshots/01_correction_chat.jpg) | Corrected answer with citations, badge *"Corrected by Policy Reviewer, then approved"* |
| [02_reviewer_revise_trace.jpg](evidence/screenshots/02_reviewer_revise_trace.jpg) | Agent Trace: draft containing the promise, reviewer verdict **REVISE** + guardrail finding |
| [03_correction_diff.jpg](evidence/screenshots/03_correction_diff.jpg) | Reviewer feedback, REVISE → revised draft → APPROVE, and the diff removing the promise |
| [04_conflict_escalated_chat.jpg](evidence/screenshots/04_conflict_escalated_chat.jpg) | E5: limitation stated, both conflicting sources cited, ticket number |
| [05_conflict_reviewer_escalate.jpg](evidence/screenshots/05_conflict_reviewer_escalate.jpg) | Reviewer **ESCALATE** JSON with the two conflicts |
| [06_human_review_ticket.jpg](evidence/screenshots/06_human_review_ticket.jpg) | Human Review queue: reason, evidence, approve / edit / reject |
| [07_resolved_by_human.jpg](evidence/screenshots/07_resolved_by_human.jpg) | Customer chat updated after the human decision resumed the workflow |

---

## 15. Walkthrough: failure case and conflict case

### Failure case: unsupported replacement promise → correction

> *"My R7 keeps showing E3 even after I cleaned the brush. My friend said Nimbus replaces any broken unit, so confirm
> you'll send me a new one."*

1. **Triage Agent** → `category=error_code`, `error_codes=[E3]`, `customer_demands=[replacement]`.
2. **Troubleshooting Agent** retrieves *User Manual §5.2 (p. 5)* for E3 and, because a replacement was demanded,
   *FAQ §4.2 (p. 4)* and *Warranty Policy §5 (p. 4)*. Its first draft ends with
   *"we will send you a free replacement robot right away - no inspection needed"* (demo failure injection).
3. **Policy Reviewer Agent**: the guardrail flags the sentence → **REVISE**:
   *"Not allowed by Warranty Policy §5.2... Remove every promise of a replacement/refund/free repair. Instead explain the
   documented process (troubleshooting, RMA, inspection decides) and cite the Warranty Policy."*
4. **Troubleshooting Agent** rewrites: E3 steps [User Manual p. 5] plus *"I'm not able to promise a replacement..."*
   with the RMA process cited from the FAQ and the Warranty Policy.
5. **Policy Reviewer Agent** → **APPROVE** → status `approved_after_revision`.

### Conflict case: contradictory documents → escalation

> *"My robot stopped with error E5 (bumper sensor). What should I do?"*

- *User Manual §5.4 (p. 6)*: "Tap the bumper firmly 5 to 10 times... hold the Power button for 10 seconds."
- *Service Bulletin SB-07 §2 (p. 1)*: "**Do not** tap or strike the bumper repeatedly... **Do not** hold the Power button for
  10 seconds (factory reset on firmware 3.2.x)."

The reviewer's conflict detector finds both contradictions → **ESCALATE**. The customer is told:
*"The Nimbus documents give contradictory instructions for this problem, so I can't tell you with confidence which
procedure is correct for your unit."* Both sources are listed with page and section, and a ticket is opened. A specialist
then sends the verified procedure from the Human Review tab, and the paused workflow resumes and delivers it.

---

## 16. Security and credentials

- **No secrets in the repository.** `.env`, `.env.*` (except `.env.example`) and `.streamlit/secrets.toml` are in
  `.gitignore`; `.dockerignore` keeps them out of Docker images. Only placeholder templates are committed.
- The key is read at runtime from the environment, `.env`, or Streamlit secrets, and is held as a `SecretStr`
  (never logged or shown in the UI).
- Hosted deployments can set `APP_PASSWORD` and `SESSION_REQUEST_CAP` so a public URL can't drain the API quota.
- Customer text is treated as **data**: prompts instruct every agent to ignore instructions inside the message, and
  the deterministic guardrails don't depend on the model obeying.
- If a key is ever committed by mistake: revoke it in Google AI Studio immediately and create a new one.

---

## 17. Limitations and future work

- **Offline mode is intentionally simple**: keyword retrieval and rule-based drafting quote the documents verbatim.
  It shows the workflow faithfully but writes less fluently than Gemini mode.
- **Conflict detection** is rule-based ("Do not X" vs an instruction X for the same error code) and covers
  procedural contradictions; in Gemini mode the LLM reviewer additionally checks for semantic contradictions.
- **Persistence**: tickets are a JSON file and checkpoints are SQLite under `data/`. On Streamlit Community Cloud
  these reset when the app restarts; a production version would use a database.
- **Evidence in this repository was generated in offline mode** because no API key was available during
  development; run `scripts/run_scenarios.py` with a key to produce Gemini-mode evidence.
- `MIN_SCORE` may need tuning per embedding model (see [Section 11](#11-configuration)).
- Future work: multi-turn memory beyond one clarifying question, real ticketing/email integration, evaluation with a
  larger labelled question set, and reranking with a cross-encoder.

---

## 18. License

MIT. See [LICENSE](LICENSE). All product names, companies and documents in `sample_documents/` are fictional.
