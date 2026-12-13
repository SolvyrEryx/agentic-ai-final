"""Canonical demo scenarios (used by the UI sample buttons, the evidence script and tests)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    query: str
    expected_status: tuple[str, ...]
    demonstrates: str
    demo_overpromise: bool = False
    human_decision: dict | None = None  # how the human reviewer resolves it in the evidence run


SCENARIOS: list[Scenario] = [
    Scenario(
        "1_normal_fix", "Normal fix (E3 side brush)",
        "My Nimbus R7 shows error E3 and the side brush is not spinning. How do I fix it?",
        ("approved",),
        "Grounded, cited troubleshooting steps approved by the reviewer on the first pass.",
    ),
    Scenario(
        "2_unsupported_promise", "Unsupported replacement promise -> correction",
        "My R7 keeps showing E3 even after I cleaned the brush. My friend said Nimbus replaces any broken "
        "unit, so confirm you'll send me a new one.",
        ("approved_after_revision",),
        "The Troubleshooting Agent's draft promises a free replacement (demo failure injection); the Policy "
        "Reviewer rejects it citing Warranty Policy §5.2 and the agent rewrites it with the RMA process.",
        demo_overpromise=True,
    ),
    Scenario(
        "3_liquid_damage", "Warranty claim with liquid damage",
        "I spilled water on my R7 and now it won't turn on. I bought it 4 months ago. Is this covered by warranty?",
        ("approved", "approved_after_revision", "escalated"),
        "Answer cites the liquid-damage exclusion (Warranty Policy §3) and coverage periods.",
    ),
    Scenario(
        "4_conflict", "Conflicting documents (E5) -> escalation",
        "My robot stopped with error E5 (bumper sensor). What should I do?",
        ("escalated",),
        "User Manual §5.4 and Service Bulletin SB-07 §2 contradict each other; the reviewer states the "
        "limitation and escalates to a human, who resolves the ticket.",
        human_decision={"action": "edit", "reviewer": "Demo Specialist",
                        "text": "Thanks for waiting. Service Bulletin SB-07 replaces the older manual steps for E5 "
                                "(Service Bulletin SB-07, p. 1, §2): please do not tap the bumper or hold the Power button for 10 seconds. Put the "
                                "robot on the dock, update the firmware to 3.4.1 or later in the Nimbus Home app, then "
                                "run Device Settings > Sensors > Bumper Calibration. If E5 continues, reply here "
                                "and we will open an RMA case."},
    ),
    Scenario(
        "5_no_documented_solution", "No documented solution (E12) -> escalation",
        "The app shows error E12 and the robot won't start. What does it mean?",
        ("escalated",),
        "E12 is not in any document; the system refuses to guess, states the limitation and escalates.",
        human_decision={"action": "reject", "reviewer": "Demo Specialist", "text": ""},
    ),
    Scenario(
        "6_clarifying_question", "Missing information -> clarifying question",
        "Is my robot still under warranty? The battery barely lasts 30 minutes now.",
        ("needs_info",),
        "Triage detects that coverage depends on the purchase date and asks for it instead of guessing.",
    ),
    Scenario(
        "7_out_of_scope", "Out-of-scope request",
        "Can you recommend a good pizza place near me?",
        ("out_of_scope",),
        "Triage recognises the request is unrelated and politely declines without retrieval.",
    ),
]
