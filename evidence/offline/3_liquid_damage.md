# Scenario 3_liquid_damage: Warranty claim with liquid damage

- **Mode:** offline (`offline-rules / offline-hash-bow-v2`)
- **Demonstrates:** Answer cites the liquid-damage exclusion (Warranty Policy §3) and coverage periods.
- **Expected status:** approved / approved_after_revision / escalated
- **Actual status:** approved

## Customer message

> I spilled water on my R7 and now it won't turn on. I bought it 4 months ago. Is this covered by warranty?

## Agent hand-offs

1. **Triage Agent** - classified request: category=warranty_return, error_codes=[], demands=[] -> troubleshoot
2. **Troubleshooting Agent** - retrieved evidence and drafted answer: 9 passages retrieved; cited ['S4', 'S8']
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

**Limited Warranty Policy - 3. Exclusions**

- This warranty does not cover [S8]
- 3.1 Liquid damage, including spilled drinks, pet water bowls, floods, cleaning liquids, or vacuuming wet floors. [S8]
- (Replacing the battery through the battery cover, as described in the User Manual Section 6.2, is permitted.) [S8]

**FAQ - 4.4 How long is the warranty?**

- The robot and dock have a 12-month limited warranty from the date of purchase. [S4]
- The battery is covered for 6 months. [S4]
- Consumables such as brushes and filters are not covered. [S4]

## Citations

- **[S4]** FAQ (`Nimbus_R7_FAQ.pdf`), page 4, §4.4 How long is the warranty?
- **[S8]** Limited Warranty Policy (`Nimbus_Warranty_Policy.pdf`), page 2, §3. Exclusions

## Retrieved evidence

| # | Document | Page | Section | Score |
|---|---|---|---|---|
| S1 | Nimbus_R7_FAQ.pdf | 4 | 4.2 Will Nimbus send me a new robot if mine breaks? | 0.546 |
| S2 | Nimbus_Warranty_Policy.pdf | 4 | 5. Commitments Made by Nimbus Support | 0.433 |
| S3 | Nimbus_Warranty_Policy.pdf | 3 | 4. Return Merchandise Authorization (RMA) Process | 0.416 |
| S4 | Nimbus_R7_FAQ.pdf | 4 | 4.4 How long is the warranty? | 0.416 |
| S5 | Nimbus_R7_FAQ.pdf | 3 | 3.3 Can I wash the HEPA filter? | 0.286 |
| S6 | Nimbus_Warranty_Policy.pdf | 3 | 4. Return Merchandise Authorization (RMA) Process (cont.) | 0.285 |
| S7 | Nimbus_R7_FAQ.pdf | 3 | 3.2 How long does the battery last? | 0.276 |
| S8 | Nimbus_Warranty_Policy.pdf | 2 | 3. Exclusions | 0.274 |
| S9 | Nimbus_R7_FAQ.pdf | 1 | 1.1 Why can't my R7 find my Wi-Fi network? | 0.263 |
