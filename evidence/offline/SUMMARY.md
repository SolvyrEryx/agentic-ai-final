# Scenario run summary (offline mode)

- Generated: 2026-12-12T19:11:49+00:00
- Models: `offline-rules / offline-hash-bow-v2`
- Max reviewer revisions: 2

| Scenario | Title | Expected | Actual | Citations in final answer | Result |
|---|---|---|---|---|---|
| 1_normal_fix | Normal fix (E3 side brush) | approved | approved | 1 | PASS |
| 2_unsupported_promise | Unsupported replacement promise -> correction | approved_after_revision | approved_after_revision | 3 | PASS |
| 3_liquid_damage | Warranty claim with liquid damage | approved / approved_after_revision / escalated | approved | 2 | PASS |
| 4_conflict | Conflicting documents (E5) -> escalation | escalated | escalated -> resolved_by_human | 0 | PASS |
| 5_no_documented_solution | No documented solution (E12) -> escalation | escalated | escalated -> rejected_by_human | 0 | PASS |
| 6_clarifying_question | Missing information -> clarifying question | needs_info | needs_info | 0 | PASS |
| 7_out_of_scope | Out-of-scope request | out_of_scope | out_of_scope | 0 | PASS |

**7/7 scenarios took the expected route.**
