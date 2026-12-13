# Scenario 5_no_documented_solution: No documented solution (E12) -> escalation

- **Mode:** offline (`offline-rules / offline-hash-bow-v2`)
- **Demonstrates:** E12 is not in any document; the system refuses to guess, states the limitation and escalates.
- **Expected status:** escalated
- **Actual status:** escalated -> after human review: rejected_by_human

## Customer message

> The app shows error E12 and the robot won't start. What does it mean?

## Agent hand-offs

1. **Triage Agent** - classified request: category=error_code, error_codes=['E12'], demands=[] -> troubleshoot
2. **Troubleshooting Agent** - retrieved evidence and drafted answer: 6 passages retrieved; cited []
3. **Policy Reviewer Agent** - verdict ESCALATE: Error code E12 is not documented in any indexed document.
4. **Escalation** - created human-review ticket: ticket T-2F153F: Error code(s) not documented anywhere: ['E12']
5. **Human Reviewer** - decision: reject: Demo Specialist rejectd ticket T-2F153F
6. **Responder** - sent final answer: status=rejected_by_human

## Policy Reviewer output (last review)

```json
{
  "verdict": "ESCALATE",
  "issues": [
    {
      "kind": "insufficient_evidence",
      "detail": "Error code E12 is not documented in any indexed document."
    }
  ],
  "feedback_to_troubleshooter": "",
  "escalation_reason": "Error code(s) not documented anywhere: ['E12']",
  "limitation_for_customer": "Error code E12 does not appear in any Nimbus R7 document I have access to, so I can't give you a verified fix."
}
```

## Message shown to the customer while escalated

**I can't give you a verified answer yet.** Error code E12 does not appear in any Nimbus R7 document I have access to, so I can't give you a verified fix.

I've escalated your case to a Nimbus support specialist for human review (ticket **T-2F153F**). You'll get a reviewed answer here once they respond.

## Final answer (after human review)

A Nimbus support specialist reviewed your case and will contact you directly to resolve it. No automated answer was sent because it could not be verified.

_Reviewed by a Nimbus support specialist (Demo Specialist), ticket T-2F153F._

## Retrieved evidence

| # | Document | Page | Section | Score |
|---|---|---|---|---|
| S1 | Nimbus_R7_User_Manual.pdf | 5 | 5. Error Codes and Troubleshooting | 0.312 |
| S2 | Nimbus_R7_User_Manual.pdf | 8 | 7.3 Support Channels | 0.312 |
| S3 | Nimbus_R7_User_Manual.pdf | 2 | 2.3 Buttons and Indicators | 0.222 |
| S4 | Service_Bulletin_SB-07.pdf | 2 | 3. Applicability | 0.210 |
| S5 | Nimbus_R7_User_Manual.pdf | 8 | 7.1 Before You Contact Support | 0.206 |
| S6 | Service_Bulletin_SB-07.pdf | 1 | 1. Issue Description | 0.196 |
