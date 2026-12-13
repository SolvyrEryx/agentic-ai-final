"""LangGraph workflow connecting the three agents.

START -> triage --(clarify / out of scope)--> respond -> END
                 \-> troubleshoot -> review --APPROVE--> respond -> END
                          ^            |
                          +--REVISE----+
                                       \--ESCALATE--> escalate -> human_review (interrupt) -> respond -> END
"""
from __future__ import annotations

import operator
import time
from pathlib import Path
from typing import Annotated, Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.guardrails import run_guardrails
from app.agents.reviewer import run_reviewer
from app.agents.text import cited_numbers, short_doc
from app.agents.triage import run_triage
from app.agents.troubleshooter import gather_evidence, inject_overpromise, run_troubleshooter
from app.config import get_settings
from app.llm import LLMClient
from app.rag.retriever import merge_evidence
from app.schemas import Evidence
from app.tickets import TicketStore

OUT_OF_SCOPE_MSG = (
    "I'm the Nimbus R7 support assistant, so I can only help with the Nimbus R7 robot vacuum - "
    "troubleshooting, error codes, maintenance, charging, connectivity and warranty questions."
)


class SupportState(TypedDict, total=False):
    query: str
    demo_overpromise: bool
    triage: dict
    evidence: list[dict]
    draft: dict
    first_draft: dict
    guardrails: dict
    review: dict
    revision_count: int
    status: str
    final_answer: str
    citations: list[dict]
    ticket_id: str
    human_decision: dict
    trace: Annotated[list[dict], operator.add]


def _trace(agent: str, action: str, summary: str, started: float, **data: Any) -> list[dict]:
    return [{"agent": agent, "action": action, "summary": summary,
             "ms": int((time.perf_counter() - started) * 1000), "data": data}]


def _citations_for(text: str, evidence: list[dict]) -> list[dict]:
    out = []
    for n in sorted(cited_numbers(text)):
        if 1 <= n <= len(evidence):
            e = evidence[n - 1]
            out.append({"n": n, "doc": e["doc"], "doc_title": e["doc_title"], "doc_short": short_doc(e["doc_title"]),
                        "page": e["page"], "section": e["section"], "text": e["text"], "score": e["score"]})
    return out


def build_graph(llm: LLMClient, index_path: Path | None = None, checkpointer=None, tickets: TicketStore | None = None):
    settings = get_settings()
    tickets = tickets or TicketStore()

    # ---- Agent 1: Triage -------------------------------------------------
    def triage_node(state: SupportState) -> dict:
        t0 = time.perf_counter()
        result = run_triage(state["query"], llm).model_dump()
        route = ("out_of_scope" if result["category"] == "out_of_scope"
                 else "needs_info" if result["needs_clarification"] else "troubleshoot")
        return {"triage": result, "revision_count": 0, "status": route,
                "trace": _trace("Triage Agent", "classified request",
                                f"category={result['category']}, error_codes={result['error_codes']}, "
                                f"demands={result['customer_demands']} -> {route}", t0, triage=result)}

    def route_after_triage(state: SupportState) -> str:
        return "troubleshoot" if state["status"] == "troubleshoot" else "respond"

    # ---- Agent 2: Troubleshooting ----------------------------------------
    def troubleshoot_node(state: SupportState) -> dict:
        t0 = time.perf_counter()
        review = state.get("review")
        revising = bool(review and review["verdict"] == "REVISE")
        promise_issue = revising and any(i["kind"] == "unsupported_promise" for i in review["issues"])
        update: dict = {}

        if not revising:
            evidence = gather_evidence(state["triage"], llm, index_path)
            update["evidence"] = evidence
        else:
            evidence = state["evidence"]
            if promise_issue and not any(e["doc_type"] == "warranty" for e in evidence):
                extra = gather_evidence({**state["triage"], "customer_demands": ["replacement"]}, llm, index_path, include_policy=True)
                evidence = [e.model_dump() for e in merge_evidence([Evidence(**e) for e in evidence], [Evidence(**e) for e in extra])]
                update["evidence"] = evidence

        draft = run_troubleshooter(
            state["query"], state["triage"], evidence, llm,
            previous_draft=state.get("draft") if revising else None,
            review_feedback=review["feedback_to_troubleshooter"] if revising else None,
            force_policy=promise_issue,
        )
        injected = False
        if state.get("demo_overpromise") and not revising:
            draft, injected = inject_overpromise(draft), True

        draft_d = draft.model_dump()
        update["draft"] = draft_d
        if not revising:
            update["first_draft"] = draft_d
        else:
            update["revision_count"] = state.get("revision_count", 0) + 1

        action = "revised draft after reviewer feedback" if revising else "retrieved evidence and drafted answer"
        summary = (f"{len(evidence)} passages retrieved; cited {['S%d' % n for n in draft.used_sources]}"
                   + ("; DEMO failure injection added an over-promise" if injected else ""))
        update["trace"] = _trace("Troubleshooting Agent", action, summary, t0, draft=draft_d,
                                 sources=[f"S{i}: {short_doc(e['doc_title'])} p.{e['page']} §{e['section']} ({e['score']:.2f})"
                                          for i, e in enumerate(evidence, start=1)],
                                 failure_injected=injected)
        return update

    # ---- Agent 3: Policy Reviewer ----------------------------------------
    def review_node(state: SupportState) -> dict:
        t0 = time.perf_counter()
        report = run_guardrails(state["draft"]["answer"], state["evidence"], state["triage"],
                                settings.active_min_score, index_path)
        review = run_reviewer(state["query"], state["triage"], state["evidence"], state["draft"], report,
                              state.get("revision_count", 0), settings.max_revisions, llm)
        review_d = review.model_dump()
        return {"guardrails": report.model_dump(), "review": review_d,
                "trace": _trace("Policy Reviewer Agent", f"verdict {review.verdict}",
                                "; ".join(i.detail for i in review.issues) or "Answer is supported, cited and policy-compliant.",
                                t0, review=review_d, guardrails=report.summary())}

    def route_after_review(state: SupportState) -> str:
        return {"APPROVE": "respond", "REVISE": "troubleshoot", "ESCALATE": "escalate"}[state["review"]["verdict"]]

    # ---- Escalation + human-in-the-loop ----------------------------------
    def escalate_node(state: SupportState, config: RunnableConfig) -> dict:
        t0 = time.perf_counter()
        review, evidence = state["review"], state["evidence"]
        ticket = tickets.create(
            config["configurable"]["thread_id"],
            query=state["query"], category=state["triage"]["category"],
            reason=review.get("escalation_reason") or "Reviewer escalation",
            limitation=review.get("limitation_for_customer"),
            issues=review["issues"], draft_answer=state["draft"]["answer"],
            evidence=[{"n": i, "citation": f"{short_doc(e['doc_title'])}, p. {e['page']}, §{e['section']}", "text": e["text"]}
                      for i, e in enumerate(evidence, start=1)],
        )
        relevant = _citations_for(state["draft"]["answer"], evidence)
        lines = [f"**I can't give you a verified answer yet.** {review.get('limitation_for_customer') or ''}".strip()]
        conflict_details = [i["detail"] for i in review["issues"] if i["kind"] == "conflict"]
        if conflict_details:
            lines.append("What the documents say:\n" + "\n".join(f"- {d}" for d in conflict_details))
        lines.append(f"I've escalated your case to a Nimbus support specialist for human review "
                     f"(ticket **{ticket['id']}**). You'll get a reviewed answer here once they respond.")
        return {"status": "escalated", "ticket_id": ticket["id"], "final_answer": "\n\n".join(lines),
                "citations": relevant,
                "trace": _trace("Escalation", "created human-review ticket", f"ticket {ticket['id']}: {ticket['reason']}", t0,
                                ticket_id=ticket["id"])}

    def human_review_node(state: SupportState) -> dict:
        t0 = time.perf_counter()
        decision = interrupt({"ticket_id": state["ticket_id"], "query": state["query"], "draft": state["draft"]["answer"],
                              "reason": state["review"].get("escalation_reason")})
        return {"human_decision": decision,
                "trace": _trace("Human Reviewer", f"decision: {decision.get('action')}",
                                f"{decision.get('reviewer', 'specialist')} {decision.get('action')}d ticket {state['ticket_id']}",
                                t0, decision=decision)}

    # ---- Final response ----------------------------------------------------
    def respond_node(state: SupportState) -> dict:
        t0 = time.perf_counter()
        status, evidence = state["status"], state.get("evidence", [])
        decision = state.get("human_decision")
        citations: list[dict] = []
        if status == "out_of_scope":
            answer = OUT_OF_SCOPE_MSG
        elif status == "needs_info":
            answer = state["triage"]["clarifying_question"]
        elif decision:
            action = decision.get("action")
            if action == "approve":
                answer, status = state["draft"]["answer"], "resolved_by_human"
            elif action == "edit":
                answer, status = decision.get("text", "").strip(), "resolved_by_human"
            else:
                answer, status = (decision.get("text") or
                                  "A Nimbus support specialist reviewed your case and will contact you directly "
                                  "to resolve it. No automated answer was sent because it could not be verified."), "rejected_by_human"
            answer += f"\n\n_Reviewed by a Nimbus support specialist ({decision.get('reviewer', 'specialist')}), ticket {state['ticket_id']}._"
            citations = _citations_for(answer, evidence)
        else:
            answer = state["draft"]["answer"]
            status = "approved_after_revision" if state.get("revision_count", 0) > 0 else "approved"
            citations = _citations_for(answer, evidence)
        return {"final_answer": answer, "status": status, "citations": citations,
                "trace": _trace("Responder", "sent final answer", f"status={status}", t0)}

    g = StateGraph(SupportState)
    g.add_node("triage", triage_node)
    g.add_node("troubleshoot", troubleshoot_node)
    g.add_node("review", review_node)
    g.add_node("escalate", escalate_node)
    g.add_node("human_review", human_review_node)
    g.add_node("respond", respond_node)
    g.add_edge(START, "triage")
    g.add_conditional_edges("triage", route_after_triage, {"troubleshoot": "troubleshoot", "respond": "respond"})
    g.add_edge("troubleshoot", "review")
    g.add_conditional_edges("review", route_after_review,
                            {"respond": "respond", "troubleshoot": "troubleshoot", "escalate": "escalate"})
    g.add_edge("escalate", "human_review")
    g.add_edge("human_review", "respond")
    g.add_edge("respond", END)
    return g.compile(checkpointer=checkpointer)
