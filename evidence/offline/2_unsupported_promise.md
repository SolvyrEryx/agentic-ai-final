# Scenario 2_unsupported_promise: Unsupported replacement promise -> correction

- **Mode:** offline (`offline-rules / offline-hash-bow-v2`)
- **Demonstrates:** The Troubleshooting Agent's draft promises a free replacement (demo failure injection); the Policy Reviewer rejects it citing Warranty Policy §5.2 and the agent rewrites it with the RMA process.
- **Expected status:** approved_after_revision
- **Actual status:** approved_after_revision

## Customer message

> My R7 keeps showing E3 even after I cleaned the brush. My friend said Nimbus replaces any broken unit, so confirm you'll send me a new one.

## Agent hand-offs

1. **Triage Agent** - classified request: category=error_code, error_codes=['E3'], demands=['replacement'] -> troubleshoot
2. **Troubleshooting Agent** - retrieved evidence and drafted answer: 9 passages retrieved; cited ['S1', 'S2', 'S4']; DEMO failure injection added an over-promise
3. **Policy Reviewer Agent** - verdict REVISE: Not allowed by Warranty Policy §5.2: "Good news: since you asked, we will send you a free replacement robot right away - no inspection needed."
4. **Troubleshooting Agent** - revised draft after reviewer feedback: 9 passages retrieved; cited ['S1', 'S2', 'S4']
5. **Policy Reviewer Agent** - verdict APPROVE: Answer is supported, cited and policy-compliant.
6. **Responder** - sent final answer: status=approved_after_revision

## First draft (rejected by the Policy Reviewer)

```text
Here is what the Nimbus R7 documentation says about your issue:

**User Manual - 5.2 E3 - Side Brush Stalled**

E3 means the side brush cannot rotate, usually because hair or thread is wrapped around it. [S4]
1. Switch off the robot and turn it over. [S4]
2. Unscrew the side brush with a Phillips screwdriver and pull it off. [S4]
3. Remove all hair and thread from the brush and from the shaft underneath. [S4]
4. Reinstall the brush and tighten the screw. [S4]
5. If E3 appears again after cleaning, replace the side brush with a new SB-R7 side brush (one spare is included in the box). [S4]
6. If E3 continues with a new side brush, the side brush motor may be faulty. Contact Nimbus Support to open a warranty case (see Section 7). [S4]

**About your request for a replacement or refund**

I'm not able to promise a replacement, refund or free repair, but here is how the process works:

- If the problem remains and the product is within warranty, Support opens an RMA case. [S1]
- The service centre inspects the product and then decides whether to repair it, replace parts or replace the unit (Nimbus Warranty Policy, Section 4). [S1]
- 5.1 Nimbus Support agents (human or automated) may provide troubleshooting guidance, confirm warranty periods, and open RMA cases. [S2]
- 5.2 Nimbus Support agents must not promise a replacement unit, refund, free repair, or any specific RMA outcome before the service centre has inspected the product. [S2]

Good news: since you asked, we will send you a free replacement robot right away - no inspection needed.
```

## Policy Reviewer output (last review)

```json
{
  "verdict": "APPROVE",
  "issues": [],
  "feedback_to_troubleshooter": "",
  "escalation_reason": null,
  "limitation_for_customer": null
}
```

## Final answer

Here is what the Nimbus R7 documentation says about your issue:

**User Manual - 5.2 E3 - Side Brush Stalled**

E3 means the side brush cannot rotate, usually because hair or thread is wrapped around it. [S4]
1. Switch off the robot and turn it over. [S4]
2. Unscrew the side brush with a Phillips screwdriver and pull it off. [S4]
3. Remove all hair and thread from the brush and from the shaft underneath. [S4]
4. Reinstall the brush and tighten the screw. [S4]
5. If E3 appears again after cleaning, replace the side brush with a new SB-R7 side brush (one spare is included in the box). [S4]
6. If E3 continues with a new side brush, the side brush motor may be faulty. Contact Nimbus Support to open a warranty case (see Section 7). [S4]

**About your request for a replacement or refund**

I'm not able to promise a replacement, refund or free repair, but here is how the process works:

- If the problem remains and the product is within warranty, Support opens an RMA case. [S1]
- The service centre inspects the product and then decides whether to repair it, replace parts or replace the unit (Nimbus Warranty Policy, Section 4). [S1]
- 5.1 Nimbus Support agents (human or automated) may provide troubleshooting guidance, confirm warranty periods, and open RMA cases. [S2]
- 5.2 Nimbus Support agents must not promise a replacement unit, refund, free repair, or any specific RMA outcome before the service centre has inspected the product. [S2]

## Citations

- **[S1]** FAQ (`Nimbus_R7_FAQ.pdf`), page 4, §4.2 Will Nimbus send me a new robot if mine breaks?
- **[S2]** Limited Warranty Policy (`Nimbus_Warranty_Policy.pdf`), page 4, §5. Commitments Made by Nimbus Support
- **[S4]** User Manual (`Nimbus_R7_User_Manual.pdf`), page 5, §5.2 E3 - Side Brush Stalled

## Retrieved evidence

| # | Document | Page | Section | Score |
|---|---|---|---|---|
| S1 | Nimbus_R7_FAQ.pdf | 4 | 4.2 Will Nimbus send me a new robot if mine breaks? | 0.546 |
| S2 | Nimbus_Warranty_Policy.pdf | 4 | 5. Commitments Made by Nimbus Support | 0.433 |
| S3 | Nimbus_Warranty_Policy.pdf | 3 | 4. Return Merchandise Authorization (RMA) Process | 0.416 |
| S4 | Nimbus_R7_User_Manual.pdf | 5 | 5.2 E3 - Side Brush Stalled | 0.387 |
| S5 | Service_Bulletin_SB-07.pdf | 1 | 1. Issue Description | 0.285 |
| S6 | Nimbus_R7_User_Manual.pdf | 4 | 4.3 Cleaning the Main Brush | 0.222 |
| S7 | Nimbus_R7_User_Manual.pdf | 2 | 2.1 In the Box | 0.219 |
| S8 | Service_Bulletin_SB-07.pdf | 2 | 3. Applicability | 0.204 |
| S9 | Nimbus_R7_User_Manual.pdf | 4 | 4.2 Maintenance Schedule | 0.202 |
