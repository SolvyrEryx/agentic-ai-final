"""Agent 2 - Troubleshooting Agent: retrieves evidence and drafts a cited answer."""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.agents.models import TroubleshootingDraft
from app.agents.prompts import TROUBLESHOOTER_SYSTEM, format_sources
from app.agents.text import cited_numbers, relevance, sentences, short_doc, split_steps, stems
from app.config import get_settings
from app.llm import LLMClient, is_offline
from app.rag.retriever import merge_evidence, retrieve

POLICY_QUERY = (
    "support must not promise replacement unit refund free repair before inspection; "
    "RMA process; service centre decides repair or replace after inspection"
)
# Used only when the "over-promising agent" demo switch is on (failure injection).
INJECTED_PROMISE = "Good news: since you asked, we will send you a free replacement robot right away - no inspection needed."
_POLICY_HINT = re.compile(r"promise|inspect|RMA|refund|replace|retailer", re.IGNORECASE)


def gather_evidence(triage: dict, llm: LLMClient, path: Path | None = None, include_policy: bool = False) -> list[dict]:
    settings = get_settings()
    main = retrieve(triage["search_query"], category=triage["category"], key_terms=triage["error_codes"],
                    top_k=settings.top_k, llm=llm, path=path)
    lists = [main]
    if include_policy or triage["customer_demands"] or triage["category"] == "warranty_return":
        lists.append(retrieve(POLICY_QUERY, category="warranty_return", top_k=3, llm=llm, path=path))
    merged = merge_evidence(*lists)[: settings.top_k + 3]
    return [e.model_dump() for e in merged]


def _mentions(e: dict, code: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(code)}(?![A-Za-z0-9])", f"{e['section']} {e['text']} {e['doc_title']}") is not None


def offline_draft(query: str, triage: dict, evidence: list[dict], min_score: float, force_policy: bool = False) -> TroubleshootingDraft:
    """Rule-based drafting: quotes the most relevant procedure(s) with citations."""
    num = {e["chunk_id"]: i for i, e in enumerate(evidence, start=1)}
    q_stems = stems(f"{query} {' '.join(triage['error_codes'])}")
    codes = triage["error_codes"]

    pool = [e for e in evidence if e["score"] >= min_score]
    if triage["category"] != "warranty_return":
        pool = [e for e in pool if e["doc_type"] != "warranty"]

    def overlap(e: dict) -> int:  # how many of the customer's own words the passage contains
        return len(stems(f"{e['section']} {e['text']}") & q_stems)

    if codes:
        pool = [e for e in pool if any(_mentions(e, c) for c in codes)]
        # keep procedural chunks (numbered steps) first
        pool.sort(key=lambda e: (len(split_steps(e["text"])[1]) == 0, -(overlap(e) + e["score"])))
    else:
        pool.sort(key=lambda e: -(overlap(e) + e["score"]))
    selected = pool[:2]

    blocks: list[str] = []
    for e in selected:
        n = num[e["chunk_id"]]
        intro, steps = split_steps(e["text"])
        lines = [f"**{short_doc(e['doc_title'])} - {e['section']}**"]
        if steps:
            if intro:
                lines.append(f"{intro} [S{n}]")
            lines += [f"{i}. {s} [S{n}]" for i, s in enumerate(steps, start=1)]
        else:
            sents = sentences(e["text"])
            best = sorted(sents, key=lambda s: relevance(s, q_stems), reverse=True)[:3]
            lines += [f"- {s} [S{n}]" for s in sents if s in best]
        blocks.append(lines[0] + "\n\n" + "\n".join(lines[1:]))

    if triage["customer_demands"] or force_policy:
        policy = [e for e in evidence if e["doc_type"] in ("warranty", "faq") and _POLICY_HINT.search(e["text"])]
        policy_lines = []
        for e in policy[:2]:
            n = num[e["chunk_id"]]
            picked = [s for s in sentences(e["text"]) if _POLICY_HINT.search(s)][:2]
            policy_lines += [f"- {s} [S{n}]" for s in picked]
        if policy_lines:
            blocks.append("**About your request for a replacement or refund**\n\nI'm not able to promise a replacement, "
                          "refund or free repair, but here is how the process works:\n\n" + "\n".join(policy_lines))

    limitations = None
    if not selected:
        limitations = "The documentation does not contain a procedure that matches this problem."
        blocks.insert(0, "I could not find a documented solution for this problem in the Nimbus R7 documentation.")
    else:
        blocks.insert(0, "Here is what the Nimbus R7 documentation says about your issue:")
    answer = "\n\n".join(blocks)
    return TroubleshootingDraft(answer=answer, used_sources=sorted(cited_numbers(answer)), limitations=limitations)


def run_troubleshooter(
    query: str,
    triage: dict,
    evidence: list[dict],
    llm: LLMClient,
    previous_draft: dict | None = None,
    review_feedback: str | None = None,
    force_policy: bool = False,
) -> TroubleshootingDraft:
    settings = get_settings()
    if is_offline(llm):
        return offline_draft(query, triage, evidence, settings.active_min_score, force_policy=force_policy)

    prompt = (
        f"Customer message:\n\"\"\"\n{query}\n\"\"\"\n\n"
        f"Triage result:\n{json.dumps(triage, ensure_ascii=False)}\n\n"
        f"Sources:\n{format_sources(evidence)}"
    )
    if previous_draft and review_feedback:
        prompt += (
            "\n\nYour previous draft was REJECTED by the Policy Reviewer.\n"
            f"Previous draft:\n{previous_draft['answer']}\n\nReviewer feedback:\n{review_feedback}\n\n"
            "Rewrite the answer so that it fixes every issue. Keep only supported, cited content."
        )
    draft = llm.generate_structured(TROUBLESHOOTER_SYSTEM, prompt, TroubleshootingDraft, temperature=0.2)
    draft.used_sources = sorted(cited_numbers(draft.answer))
    return draft


def inject_overpromise(draft: TroubleshootingDraft) -> TroubleshootingDraft:
    """Demo failure injection: simulate an agent that over-promises."""
    return draft.model_copy(update={"answer": f"{draft.answer}\n\n{INJECTED_PROMISE}"})
