"""Agent 3 - Policy Reviewer Agent: checks the draft against evidence and policy.

Decision = deterministic guardrails (hard rules) + LLM review (Gemini mode).
Hard rules always win:
  * conflict / undocumented error code / weak evidence  -> ESCALATE
  * unsupported promise / bad or missing citations       -> REVISE (ESCALATE once revisions are used up)
"""
from __future__ import annotations

import json

from app.agents.guardrails import GuardrailReport
from app.agents.models import ReviewIssue, ReviewResult
from app.agents.prompts import REVIEWER_SYSTEM, format_sources
from app.llm import LLMClient, is_offline


def _issues_from(report: GuardrailReport) -> list[ReviewIssue]:
    issues = [ReviewIssue(kind="unsupported_promise", detail=f"Not allowed by Warranty Policy §5.2: \"{p}\"")
              for p in report.unsupported_promises]
    if report.invalid_citations:
        issues.append(ReviewIssue(kind="invalid_citation", detail=f"Cites sources that were not retrieved: {report.invalid_citations}"))
    if report.missing_citations:
        issues.append(ReviewIssue(kind="missing_citation", detail="The answer makes claims without any citation."))
    for code in report.unknown_error_codes:
        issues.append(ReviewIssue(kind="insufficient_evidence", detail=f"Error code {code} is not documented in any indexed document."))
    if report.low_evidence:
        issues.append(ReviewIssue(kind="insufficient_evidence", detail=f"Retrieved evidence is weak (top score {report.top_score:.2f})."))
    issues += [ReviewIssue(kind="conflict", detail=c) for c in report.conflicts]
    return issues


def _limitation(report: GuardrailReport) -> str:
    if report.conflicts:
        return ("The Nimbus documents give contradictory instructions for this problem, so I can't tell you "
                "with confidence which procedure is correct for your unit.")
    if report.unknown_error_codes:
        return (f"Error code {', '.join(report.unknown_error_codes)} does not appear in any Nimbus R7 document "
                "I have access to, so I can't give you a verified fix.")
    if report.low_evidence:
        return "The Nimbus documentation I have access to does not cover this question."
    return "I couldn't produce an answer that is fully supported by the documentation."


def rule_review(report: GuardrailReport, revision_count: int, max_revisions: int) -> ReviewResult:
    issues = _issues_from(report)
    if report.needs_escalation:
        return ReviewResult(verdict="ESCALATE", issues=issues, feedback_to_troubleshooter="",
                            escalation_reason="; ".join(report.summary()), limitation_for_customer=_limitation(report))
    if report.needs_revision:
        if revision_count >= max_revisions:
            return ReviewResult(verdict="ESCALATE", issues=issues, feedback_to_troubleshooter="",
                                escalation_reason="Draft still violates policy after the maximum number of revisions.",
                                limitation_for_customer=_limitation(report))
        feedback = []
        if report.unsupported_promises:
            feedback.append("Remove every promise of a replacement/refund/free repair. Instead explain the documented "
                            "process (troubleshooting, RMA, inspection decides) and cite the Warranty Policy.")
        if report.invalid_citations or report.missing_citations:
            feedback.append("Cite every claim with a valid [S#] marker from the provided sources only.")
        return ReviewResult(verdict="REVISE", issues=issues, feedback_to_troubleshooter=" ".join(feedback),
                            escalation_reason=None, limitation_for_customer=None)
    return ReviewResult(verdict="APPROVE", issues=[], feedback_to_troubleshooter="", escalation_reason=None,
                        limitation_for_customer=None)


def run_reviewer(
    query: str,
    triage: dict,
    evidence: list[dict],
    draft: dict,
    report: GuardrailReport,
    revision_count: int,
    max_revisions: int,
    llm: LLMClient,
) -> ReviewResult:
    ruled = rule_review(report, revision_count, max_revisions)
    if is_offline(llm) or ruled.verdict != "APPROVE":
        return ruled  # hard rules decided (or offline mode)

    prompt = (
        f"Customer message:\n\"\"\"\n{query}\n\"\"\"\n\nTriage:\n{json.dumps(triage, ensure_ascii=False)}\n\n"
        f"Sources:\n{format_sources(evidence)}\n\nDraft answer to review:\n{draft['answer']}\n\n"
        f"Draft's stated limitations: {draft.get('limitations') or 'none'}\n\n"
        f"Deterministic guardrail findings:\n- " + "\n- ".join(report.summary()) +
        f"\n\nRevisions already used: {revision_count} of {max_revisions}."
    )
    review = llm.generate_structured(REVIEWER_SYSTEM, prompt, ReviewResult, temperature=0.0)
    if review.verdict == "REVISE" and revision_count >= max_revisions:
        review.verdict = "ESCALATE"
        review.escalation_reason = review.escalation_reason or "Draft still not acceptable after the maximum revisions."
    if review.verdict == "ESCALATE" and not review.limitation_for_customer:
        review.limitation_for_customer = "I couldn't verify a complete answer from the Nimbus documentation."
    return review
