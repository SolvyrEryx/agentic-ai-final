from app.agents.guardrails import find_conflicts, find_unsupported_promises, run_guardrails
from app.agents.reviewer import rule_review
from app.agents.triage import offline_triage
from app.config import DOCS_DIR
from app.rag.ingest import chunk_directory


def _ev(pred):
    return [dict(c.model_dump(), score=0.6) for c in chunk_directory(DOCS_DIR) if pred(c)]


# ---------------------------------------------------------------- promises
def test_detects_unsupported_promises():
    for text in [
        "Good news: we will send you a free replacement robot right away.",
        "Nimbus will replace your unit.",
        "Don't worry, you'll get a full refund.",
        "I will send you a new robot today.",
    ]:
        assert find_unsupported_promises(text), text


def test_allows_policy_compliant_wording():
    for text in [
        "Support cannot promise a replacement or refund before inspection [S2].",
        "After inspection, the service centre decides whether to repair or replace the product [S3].",
        "Replace the side brush with a new SB-R7 side brush [S1].",
        "If E3 continues, contact Nimbus Support to open a warranty case [S1].",
    ]:
        assert not find_unsupported_promises(text), text


def test_promise_on_its_own_line_is_not_masked_by_previous_negation():
    answer = "- Agents must not promise a replacement before inspection. [S2]\n\nWe will send you a new robot today."
    assert find_unsupported_promises(answer) == ["We will send you a new robot today."]


# ---------------------------------------------------------------- conflicts
def test_detects_manual_vs_bulletin_conflict_for_e5():
    conflicts = find_conflicts(_ev(lambda c: "E5" in c.text or "E5" in c.section), ["E5"])
    assert len(conflicts) == 2
    assert all("Service Bulletin SB-07" in c and "User Manual" in c for c in conflicts)


def test_no_conflict_for_e3():
    assert find_conflicts(_ev(lambda c: "E3" in c.text), ["E3"]) == []


# ---------------------------------------------------------------- full report + verdicts
def _report(answer, evidence, codes=(), known=True, min_score=0.1):
    triage = {"error_codes": list(codes)}
    return run_guardrails(answer, evidence, triage, min_score, term_lookup=lambda t: known)


def test_invalid_and_missing_citations():
    ev = _ev(lambda c: "E3" in c.text)
    assert _report("Do this [S9].", ev).invalid_citations == [9]
    assert _report("Do this. Then do that.", ev).missing_citations


def test_verdicts():
    ev = _ev(lambda c: "E3" in c.text)
    ok = _report("Clean the brush [S1].", ev, codes=["E3"])
    assert rule_review(ok, 0, 2).verdict == "APPROVE"

    promise = _report("Clean the brush [S1].\nWe will send you a new robot.", ev, codes=["E3"])
    assert rule_review(promise, 0, 2).verdict == "REVISE"
    assert rule_review(promise, 2, 2).verdict == "ESCALATE"  # revisions used up

    unknown = _report("Nothing documented.", ev, codes=["E12"], known=False)
    review = rule_review(unknown, 0, 2)
    assert review.verdict == "ESCALATE" and "E12" in review.limitation_for_customer

    weak = _report("Something [S1].", ev, min_score=0.99)
    assert rule_review(weak, 0, 2).verdict == "ESCALATE"


# ---------------------------------------------------------------- triage
def test_offline_triage():
    t = offline_triage("My R7 shows error E5, please send me a replacement")
    assert t.category == "error_code" and t.error_codes == ["E5"] and t.customer_demands == ["replacement"]

    t = offline_triage("Is my robot still under warranty?")
    assert t.category == "warranty_return" and t.needs_clarification and t.clarifying_question

    t = offline_triage("Is my robot still under warranty? I bought it 8 months ago.")
    assert not t.needs_clarification and t.purchase_info

    assert offline_triage("What is the capital of France?").category == "out_of_scope"
    assert offline_triage("The app says my robot is offline").category == "connectivity"
