# Scenario 1_normal_fix: Normal fix (E3 side brush)

- **Mode:** offline (`offline-rules / offline-hash-bow-v2`)
- **Demonstrates:** Grounded, cited troubleshooting steps approved by the reviewer on the first pass.
- **Expected status:** approved
- **Actual status:** approved

## Customer message

> My Nimbus R7 shows error E3 and the side brush is not spinning. How do I fix it?

## Agent hand-offs

1. **Triage Agent** - classified request: category=error_code, error_codes=['E3'], demands=[] -> troubleshoot
2. **Troubleshooting Agent** - retrieved evidence and drafted answer: 6 passages retrieved; cited ['S1']
3. **Policy Reviewer Agent** - verdict APPROVE: Answer is supported, cited and policy-compliant.
4. **Responder** - sent final answer: status=approved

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

E3 means the side brush cannot rotate, usually because hair or thread is wrapped around it. [S1]
1. Switch off the robot and turn it over. [S1]
2. Unscrew the side brush with a Phillips screwdriver and pull it off. [S1]
3. Remove all hair and thread from the brush and from the shaft underneath. [S1]
4. Reinstall the brush and tighten the screw. [S1]
5. If E3 appears again after cleaning, replace the side brush with a new SB-R7 side brush (one spare is included in the box). [S1]
6. If E3 continues with a new side brush, the side brush motor may be faulty. Contact Nimbus Support to open a warranty case (see Section 7). [S1]

## Citations

- **[S1]** User Manual (`Nimbus_R7_User_Manual.pdf`), page 5, §5.2 E3 - Side Brush Stalled

## Retrieved evidence

| # | Document | Page | Section | Score |
|---|---|---|---|---|
| S1 | Nimbus_R7_User_Manual.pdf | 5 | 5.2 E3 - Side Brush Stalled | 0.501 |
| S2 | Service_Bulletin_SB-07.pdf | 1 | 1. Issue Description | 0.284 |
| S3 | Nimbus_R7_User_Manual.pdf | 5 | 5. Error Codes and Troubleshooting | 0.257 |
| S4 | Nimbus_R7_User_Manual.pdf | 2 | 2.1 In the Box | 0.253 |
| S5 | Nimbus_R7_User_Manual.pdf | 4 | 4.3 Cleaning the Main Brush | 0.238 |
| S6 | Nimbus_R7_User_Manual.pdf | 8 | 7.3 Support Channels | 0.184 |
