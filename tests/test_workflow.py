import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.offline import OfflineLLM
from app.scenarios import SCENARIOS
from app.service import SupportService
from app.tickets import TicketStore
from fakes import FakeLLM


@pytest.fixture()
def offline_service(tmp_path):
    return SupportService(llm=OfflineLLM(), index_path=tmp_path / "idx", checkpointer=InMemorySaver(),
                          tickets=TicketStore(tmp_path / "tickets.json"))


# ------------------------------------------------------------------ offline mode: every route
@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.key for s in SCENARIOS])
def test_scenarios_take_expected_route(offline_service, scenario):
    result = offline_service.ask(scenario.query, demo_overpromise=scenario.demo_overpromise)
    assert result["status"] in scenario.expected_status
    agents = [t["agent"] for t in result["trace"]]
    assert agents[0] == "Triage Agent" and agents[-1] in ("Responder", "Escalation")
    if result["status"] in ("approved", "approved_after_revision"):
        assert result["citations"], "approved answers must carry citations"
        for c in result["citations"]:
            assert c["doc"].endswith(".pdf") and c["page"] >= 1 and c["section"]


def test_correction_loop_removes_the_promise(offline_service):
    sc = next(s for s in SCENARIOS if s.key == "2_unsupported_promise")
    r = offline_service.ask(sc.query, demo_overpromise=True)
    verdicts = [t["action"] for t in r["trace"] if t["agent"] == "Policy Reviewer Agent"]
    assert verdicts == ["verdict REVISE", "verdict APPROVE"]
    assert "free replacement" in r["first_draft"]["answer"]
    assert "free replacement" not in r["final_answer"]
    assert any(c["doc"] == "Nimbus_Warranty_Policy.pdf" for c in r["citations"])


def test_escalation_pauses_and_human_decision_resumes(offline_service):
    r = offline_service.ask("My robot stopped with error E5 (bumper sensor). What should I do?")
    assert r["awaiting_human"] and r["status"] == "escalated"
    ticket = offline_service.tickets.by_thread(r["thread_id"])
    assert ticket["status"] == "pending" and "Conflict" in ticket["reason"]

    done = offline_service.resolve(r["thread_id"], "edit", "Tester", "Update firmware, then calibrate the bumper.")
    assert not done["awaiting_human"] and done["status"] == "resolved_by_human"
    assert "Update firmware" in done["final_answer"]
    assert offline_service.tickets.get(ticket["id"])["status"] == "edited"


def test_reject_sends_follow_up_message(offline_service):
    r = offline_service.ask("The app shows error E12 and the robot won't start.")
    done = offline_service.resolve(r["thread_id"], "reject", "Tester")
    assert done["status"] == "rejected_by_human" and "will contact you" in done["final_answer"]


# ------------------------------------------------------------------ Gemini code path with a scripted model
def _triage(**over):
    base = dict(category="error_code", product_model="Nimbus R7", error_codes=["E3"], purchase_info=None,
                symptoms="side brush stalled", customer_demands=["replacement"], needs_clarification=False,
                clarifying_question=None, search_query="E3 side brush stalled", reasoning="error code given")
    return {**base, **over}


def _gemini_service(tmp_path, responders):
    llm = FakeLLM(responders)
    svc = SupportService(llm=llm, index_path=tmp_path / "idx", checkpointer=InMemorySaver(),
                         tickets=TicketStore(tmp_path / "tickets.json"))
    return svc, llm


def test_gemini_path_revise_then_llm_approve(tmp_path):
    drafts = iter([
        {"answer": "Clean the side brush [S1].\n\nWe will send you a new robot today.", "used_sources": [1], "limitations": None},
        {"answer": "Clean the side brush [S1]. Support cannot promise a replacement before inspection [S2].",
         "used_sources": [1, 2], "limitations": None},
    ])
    svc, llm = _gemini_service(tmp_path, {
        "TriageResult": lambda s, p: _triage(),
        "TroubleshootingDraft": lambda s, p: next(drafts),
        "ReviewResult": lambda s, p: {"verdict": "APPROVE", "issues": [], "feedback_to_troubleshooter": "",
                                      "escalation_reason": None, "limitation_for_customer": None},
    })
    r = svc.ask("My R7 shows E3, send me a new one")
    assert r["status"] == "approved_after_revision"
    # guardrails caught the promise without the LLM reviewer; the LLM reviewer then approved the rewrite
    assert [c[0] for c in llm.calls] == ["TriageResult", "TroubleshootingDraft", "TroubleshootingDraft", "ReviewResult"]
    assert "REJECTED by the Policy Reviewer" in llm.calls[2][1]  # feedback passed back to the agent


def test_gemini_reviewer_can_escalate_insufficient_evidence(tmp_path):
    svc, _ = _gemini_service(tmp_path, {
        "TriageResult": lambda s, p: _triage(customer_demands=[], error_codes=[], category="hardware",
                                             search_query="robot falls down glass stairs"),
        "TroubleshootingDraft": lambda s, p: {"answer": "Wipe the cliff sensors [S1].", "used_sources": [1], "limitations": None},
        "ReviewResult": lambda s, p: {"verdict": "ESCALATE",
                                      "issues": [{"kind": "insufficient_evidence", "detail": "Glass stairs not covered."}],
                                      "feedback_to_troubleshooter": "", "escalation_reason": "No documented solution.",
                                      "limitation_for_customer": None},
    })
    r = svc.ask("My robot keeps falling down our glass staircase")
    assert r["status"] == "escalated" and r["awaiting_human"]
    assert "can't give you a verified answer" in r["final_answer"]


def test_gemini_triage_never_loses_typed_error_codes(tmp_path):
    svc, _ = _gemini_service(tmp_path, {
        "TriageResult": lambda s, p: _triage(error_codes=[], category="general", customer_demands=[]),
        "TroubleshootingDraft": lambda s, p: {"answer": "Clean the side brush [S1].", "used_sources": [1], "limitations": None},
        "ReviewResult": lambda s, p: {"verdict": "APPROVE", "issues": [], "feedback_to_troubleshooter": "",
                                      "escalation_reason": None, "limitation_for_customer": None},
    })
    r = svc.ask("error E3 on my R7")
    assert r["triage"]["error_codes"] == ["E3"] and r["triage"]["category"] == "error_code"
