"""FixPilot - Streamlit front end.

Run locally:   streamlit run streamlit_app.py
"""
from __future__ import annotations

import difflib
import html

import streamlit as st

st.set_page_config(page_title="FixPilot - Nimbus R7 Support", page_icon="🛠️", layout="wide")

from app.config import DOCS_DIR, get_settings  # noqa: E402
from app.llm import MissingAPIKeyError  # noqa: E402
from app.scenarios import SCENARIOS  # noqa: E402
from app.ui.diagram import WORKFLOW_DOT  # noqa: E402

settings = get_settings()

STATUS_BADGES = {
    "approved": ("✅ Approved by Policy Reviewer", "green"),
    "approved_after_revision": ("✏️ Corrected by Policy Reviewer, then approved", "orange"),
    "escalated": ("🚩 Escalated to human review", "red"),
    "resolved_by_human": ("🧑‍💼 Resolved by human specialist", "blue"),
    "rejected_by_human": ("🧑‍💼 Handled by human specialist", "blue"),
    "needs_info": ("❓ More information needed", "violet"),
    "out_of_scope": ("🚫 Out of scope", "gray"),
}


# --------------------------------------------------------------------------- setup
@st.cache_resource(show_spinner="Loading agents and building the document index (first run only)...")
def get_service(mode: str):
    from app.service import SupportService

    return SupportService()


def password_gate() -> None:
    pw = settings.app_password.get_secret_value() if settings.app_password else ""
    if not pw or st.session_state.get("authed"):
        return
    st.title("🛠️ FixPilot")
    entered = st.text_input("App password", type="password")
    if entered and entered == pw:
        st.session_state.authed = True
        st.rerun()
    elif entered:
        st.error("Wrong password.")
    st.stop()


def init_state() -> None:
    st.session_state.setdefault("messages", [])       # chat history
    st.session_state.setdefault("runs", {})           # thread_id -> latest result
    st.session_state.setdefault("last_thread", None)
    st.session_state.setdefault("request_count", 0)
    st.session_state.setdefault("pending_clarification", None)  # original question awaiting details


def badge(status: str) -> None:
    label, color = STATUS_BADGES.get(status, (status, "gray"))
    st.markdown(f":{color}-badge[{label}]")


def render_citations(citations: list[dict], key: str) -> None:
    if not citations:
        return
    with st.expander(f"📚 Sources ({len(citations)})", expanded=False):
        for c in citations:
            st.markdown(f"**[S{c['n']}] {c['doc_short']}** - page {c['page']}, §{c['section']}  \n"
                        f"<span style='color:gray;font-size:0.85em'>{html.escape(c['doc'])} · similarity {c['score']:.2f}</span>",
                        unsafe_allow_html=True)
            st.caption(c["text"][:600] + ("..." if len(c["text"]) > 600 else ""))


def render_assistant(msg: dict, idx: int) -> None:
    run = st.session_state.runs.get(msg.get("thread_id"), msg)
    badge(run.get("status", ""))
    st.markdown(run.get("final_answer", msg.get("content", "")))
    render_citations(run.get("citations", []), key=f"c{idx}")
    if run.get("trace"):
        st.caption(f"Agents involved: {' → '.join(dict.fromkeys(t['agent'] for t in run['trace']))} · "
                   "see the **Agent Trace** tab for the hand-offs.")


# --------------------------------------------------------------------------- actions
def submit(query: str, demo: bool) -> None:
    cap = settings.session_request_cap
    if cap and st.session_state.request_count >= cap:
        st.warning(f"Session limit of {cap} questions reached (protects the API quota). Reload the page to start over.")
        return
    full_query = query
    if st.session_state.pending_clarification:
        full_query = f"{st.session_state.pending_clarification}\nAdditional information from the customer: {query}"
        st.session_state.pending_clarification = None

    st.session_state.messages.append({"role": "user", "content": query})
    try:
        with st.spinner("Triage → Troubleshooting → Policy review..."):
            result = get_service(settings.resolved_mode).ask(full_query, demo_overpromise=demo)
    except MissingAPIKeyError as exc:
        st.session_state.messages.append({"role": "assistant", "content": f"⚠️ {exc}", "status": "out_of_scope"})
        return
    except Exception as exc:  # surface API/quota problems instead of a stack trace
        st.session_state.messages.append({"role": "assistant", "content": f"⚠️ The request failed: `{exc}`",
                                          "status": "out_of_scope"})
        return
    st.session_state.request_count += 1
    st.session_state.runs[result["thread_id"]] = result
    st.session_state.last_thread = result["thread_id"]
    if result["status"] == "needs_info":
        st.session_state.pending_clarification = full_query
    st.session_state.messages.append({"role": "assistant", "thread_id": result["thread_id"]})


# --------------------------------------------------------------------------- tabs
def tab_chat(demo: bool) -> None:
    st.subheader("Ask Nimbus R7 support")
    if not st.session_state.messages:
        st.info("Ask a question about the (fictional) Nimbus R7 robot vacuum, or pick a sample scenario in the sidebar.")
    for i, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🛠️"):
            if msg["role"] == "user":
                st.markdown(msg["content"])
            elif "thread_id" in msg:
                render_assistant(msg, i)
            else:
                st.markdown(msg["content"])
    if st.session_state.pending_clarification:
        st.caption("↩️ Your next message will be added to your previous question.")


def tab_trace() -> None:
    runs = st.session_state.runs
    if not runs:
        st.info("Ask a question first - every agent hand-off will be shown here.")
        return
    options = list(runs.keys())[::-1]
    labels = {t: f"{runs[t]['query'][:70]}... [{runs[t]['status']}]" for t in options}
    default = options.index(st.session_state.last_thread) if st.session_state.last_thread in options else 0
    thread = st.selectbox("Conversation turn", options, index=default, format_func=lambda t: labels[t])
    run = runs[thread]

    st.markdown(f"**Customer message:** {run['query']}")
    badge(run["status"])
    for step_no, t in enumerate(run.get("trace", []), start=1):
        icon = {"Triage Agent": "🧭", "Troubleshooting Agent": "🔧", "Policy Reviewer Agent": "🛡️",
                "Escalation": "🚩", "Human Reviewer": "🧑‍💼", "Responder": "📨"}.get(t["agent"], "•")
        with st.expander(f"{step_no}. {icon} **{t['agent']}** - {t['action']} ({t['ms']} ms)", expanded=step_no <= 3):
            st.write(t["summary"])
            data = t.get("data", {})
            if "triage" in data:
                st.json(data["triage"])
            if "sources" in data:
                st.markdown("**Retrieved passages passed to the agent:**\n" + "\n".join(f"- {s}" for s in data["sources"]))
            if "draft" in data:
                if data.get("failure_injected"):
                    st.warning("Demo failure injection: an over-promise was appended to this draft on purpose.")
                st.markdown("**Draft handed to the Policy Reviewer:**")
                st.code(data["draft"]["answer"], language="markdown")
            if "guardrails" in data:
                st.markdown("**Deterministic guardrails:**\n" + "\n".join(f"- {g}" for g in data["guardrails"]))
            if "review" in data:
                st.json(data["review"])
            if "decision" in data:
                st.json(data["decision"])

    first, final = run.get("first_draft"), run.get("draft")
    if first and final and first["answer"] != final["answer"]:
        st.markdown("#### What the Policy Reviewer changed")
        diff = difflib.unified_diff(first["answer"].splitlines(), final["answer"].splitlines(),
                                    "first draft", "revised draft", lineterm="")
        st.code("\n".join(diff), language="diff")


def tab_review() -> None:
    svc = get_service(settings.resolved_mode)
    pending = svc.tickets.pending()
    st.subheader(f"Human review queue ({len(pending)} pending)")
    st.caption("Escalated cases pause the LangGraph run (interrupt). A decision here resumes it and "
               "updates the customer's chat.")
    if not pending:
        st.success("No tickets waiting for review.")
    for t in pending:
        with st.container(border=True):
            st.markdown(f"### Ticket {t['id']} · {t['category']}")
            st.markdown(f"**Customer:** {t['query']}")
            st.error(f"**Why escalated:** {t['reason']}")
            if t.get("limitation"):
                st.caption(f"Told to customer: {t['limitation']}")
            with st.expander("Agents' draft answer (not sent)"):
                st.markdown(t["draft_answer"])
            with st.expander("Evidence retrieved"):
                for e in t["evidence"]:
                    st.markdown(f"**[S{e['n']}] {e['citation']}**")
                    st.caption(e["text"])
            reviewer = st.text_input("Reviewer name", value="Support Specialist", key=f"r_{t['id']}")
            text = st.text_area("Reply to customer (used for 'Edit & send' / 'Reject')", value="",
                                key=f"t_{t['id']}", height=120,
                                placeholder="Write the verified answer, or leave empty when rejecting to send a standard follow-up message.")
            c1, c2, c3 = st.columns(3)
            action = None
            if c1.button("✅ Approve agents' draft", key=f"a_{t['id']}"):
                action = "approve"
            if c2.button("✏️ Edit & send", key=f"e_{t['id']}", disabled=not text.strip()):
                action = "edit"
            if c3.button("⛔ Reject (specialist will follow up)", key=f"x_{t['id']}"):
                action = "reject"
            if action:
                result = svc.resolve(t["thread_id"], action, reviewer, text)
                st.session_state.runs[t["thread_id"]] = result
                st.session_state.last_thread = t["thread_id"]
                st.rerun()

    resolved = [t for t in svc.tickets.all() if t["status"] != "pending"]
    if resolved:
        st.markdown("#### Resolved tickets")
        for t in resolved:
            st.markdown(f"- **{t['id']}** ({t['status']} by {t.get('reviewer', '?')}): {t['query'][:90]}")


def tab_documents() -> None:
    from app.rag.store import build_index, index_stats

    svc = get_service(settings.resolved_mode)
    st.subheader("Indexed documents")
    st.caption("All documents describe a fictional product and company, written for this project.")
    stats = index_stats(svc.index_path)
    for pdf in sorted(DOCS_DIR.glob("*.pdf")):
        c1, c2 = st.columns([4, 1])
        c1.markdown(f"📄 **{pdf.name}** - {stats.get(pdf.name, 0)} chunks")
        c2.download_button("Download", pdf.read_bytes(), file_name=pdf.name, mime="application/pdf", key=pdf.name)
    st.divider()
    if st.button("🔄 Rebuild index"):
        with st.spinner("Re-indexing..."):
            chunks = build_index(path=svc.index_path, llm=svc.llm)
        st.success(f"Indexed {len(chunks)} chunks.")


def tab_how() -> None:
    st.subheader("How FixPilot works")
    st.graphviz_chart(WORKFLOW_DOT, use_container_width=False)
    st.markdown("""
| Agent | Responsibility | Passes on |
|---|---|---|
| 🧭 **Triage Agent** | Classifies the request (error code, hardware, battery, connectivity, warranty/return, out of scope), extracts error codes, purchase date and explicit demands; asks a clarifying question when coverage depends on missing facts. | Structured triage JSON |
| 🔧 **Troubleshooting Agent** | Retrieves passages from the vector index (category-aware, error-code boosted, plus warranty policy when a remedy is demanded) and drafts numbered steps where every claim carries a `[S#]` citation. On REVISE it rewrites using the reviewer's feedback. | Draft + evidence |
| 🛡️ **Policy Reviewer Agent** | Runs deterministic guardrails (unsupported promises, invalid/missing citations, undocumented error codes, weak evidence, cross-document contradictions) and, in Gemini mode, a claim-by-claim LLM review. Verdict: APPROVE, REVISE, or ESCALATE. | Verdict, issues, feedback |
| 🧑‍💼 **Human reviewer** | Receives escalated tickets, then approves, edits or rejects; the paused LangGraph run resumes with the decision. | Final answer |
""")
    st.markdown("**Citations** use the format *document, page, section* and are taken from chunk metadata, "
                "never from the model's memory.")


# --------------------------------------------------------------------------- page
password_gate()
init_state()

with st.sidebar:
    st.title("🛠️ FixPilot")
    st.caption("Multi-agent support assistant for the fictional **Nimbus R7** robot vacuum")
    if settings.resolved_mode == "gemini":
        st.success(f"Mode: **Gemini** (`{settings.gemini_model}`)")
    else:
        st.warning("Mode: **Offline** - no API key configured. Agents use transparent rule-based logic and "
                   "keyword search. Add `GEMINI_API_KEY` to enable Gemini.")
    demo = st.toggle("Demo: over-promising agent", value=False,
                     help="Failure injection: the Troubleshooting Agent appends an unsupported replacement "
                          "promise so you can watch the Policy Reviewer catch and correct it.")
    st.markdown("**Sample scenarios**")
    for sc in SCENARIOS:
        if st.button(sc.title, key=f"s_{sc.key}", use_container_width=True):
            st.session_state.pending_clarification = None
            submit(sc.query, demo or sc.demo_overpromise)
    st.divider()
    pending_count = len(get_service(settings.resolved_mode).tickets.pending())
    st.metric("Tickets awaiting human review", pending_count)
    if st.button("Clear conversation", use_container_width=True):
        for k in ("messages", "runs", "last_thread", "pending_clarification"):
            st.session_state.pop(k, None)
        st.rerun()

tabs = st.tabs(["💬 Ask Support", "🔍 Agent Trace", "🧑‍💼 Human Review", "📄 Documents", "🗺️ How it works"])
with tabs[0]:
    tab_chat(demo)
with tabs[1]:
    tab_trace()
with tabs[2]:
    tab_review()
with tabs[3]:
    tab_documents()
with tabs[4]:
    tab_how()

if prompt := st.chat_input("Describe your problem, e.g. 'My R7 shows E3'"):
    submit(prompt, demo)
    st.rerun()
