# Scenario 4_conflict: Conflicting documents (E5) -> escalation

- **Mode:** offline (`offline-rules / offline-hash-bow-v2`)
- **Demonstrates:** User Manual §5.4 and Service Bulletin SB-07 §2 contradict each other; the reviewer states the limitation and escalates to a human, who resolves the ticket.
- **Expected status:** escalated
- **Actual status:** escalated -> after human review: resolved_by_human

## Customer message

> My robot stopped with error E5 (bumper sensor). What should I do?

## Agent hand-offs

1. **Triage Agent** - classified request: category=error_code, error_codes=['E5'], demands=[] -> troubleshoot
2. **Troubleshooting Agent** - retrieved evidence and drafted answer: 6 passages retrieved; cited ['S2', 'S3']
3. **Policy Reviewer Agent** - verdict ESCALATE: E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says "Do not tap or strike the bumper repeatedly", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it.; E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says "Do not hold the Power button for 10 seconds", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it.
4. **Escalation** - created human-review ticket: ticket T-F57502: Conflict: E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says "Do not tap or strike the bumper repeatedly", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it.; Conflict: E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says "Do not hold the Power button for 10 seconds", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it.
5. **Human Reviewer** - decision: edit: Demo Specialist editd ticket T-F57502
6. **Responder** - sent final answer: status=resolved_by_human

## Policy Reviewer output (last review)

```json
{
  "verdict": "ESCALATE",
  "issues": [
    {
      "kind": "conflict",
      "detail": "E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says \"Do not tap or strike the bumper repeatedly\", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it."
    },
    {
      "kind": "conflict",
      "detail": "E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says \"Do not hold the Power button for 10 seconds\", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it."
    }
  ],
  "feedback_to_troubleshooter": "",
  "escalation_reason": "Conflict: E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says \"Do not tap or strike the bumper repeatedly\", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it.; Conflict: E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says \"Do not hold the Power button for 10 seconds\", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it.",
  "limitation_for_customer": "The Nimbus documents give contradictory instructions for this problem, so I can't tell you with confidence which procedure is correct for your unit."
}
```

## Message shown to the customer while escalated

**I can't give you a verified answer yet.** The Nimbus documents give contradictory instructions for this problem, so I can't tell you with confidence which procedure is correct for your unit.

What the documents say:
- E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says "Do not tap or strike the bumper repeatedly", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it.
- E5: Service Bulletin SB-07 (p. 1, §2. Recommended Procedure for E5) says "Do not hold the Power button for 10 seconds", but User Manual (p. 6, §5.4 E5 - Bumper Sensor Fault) instructs it.

I've escalated your case to a Nimbus support specialist for human review (ticket **T-F57502**). You'll get a reviewed answer here once they respond.

## Final answer (after human review)

Thanks for waiting. Service Bulletin SB-07 replaces the older manual steps for E5 (Service Bulletin SB-07, p. 1, §2): please do not tap the bumper or hold the Power button for 10 seconds. Put the robot on the dock, update the firmware to 3.4.1 or later in the Nimbus Home app, then run Device Settings > Sensors > Bumper Calibration. If E5 continues, reply here and we will open an RMA case.

_Reviewed by a Nimbus support specialist (Demo Specialist), ticket T-F57502._

## Retrieved evidence

| # | Document | Page | Section | Score |
|---|---|---|---|---|
| S1 | Service_Bulletin_SB-07.pdf | 1 | 1. Issue Description | 0.576 |
| S2 | Nimbus_R7_User_Manual.pdf | 6 | 5.4 E5 - Bumper Sensor Fault | 0.508 |
| S3 | Service_Bulletin_SB-07.pdf | 1 | 2. Recommended Procedure for E5 | 0.460 |
| S4 | Service_Bulletin_SB-07.pdf | 2 | 4. Notes for Support Staff | 0.403 |
| S5 | Service_Bulletin_SB-07.pdf | 2 | 3. Applicability | 0.381 |
| S6 | Nimbus_R7_User_Manual.pdf | 6 | 5.5 E6 - Cliff Sensor Error | 0.263 |
