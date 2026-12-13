# Sample documents (fictional)

All documents describe the **fictional** Nimbus R7 robot vacuum by the **fictional** company
"Nimbus Home Robotics". They were written for this academic project; no real product or company is described.

PDFs are generated from the Markdown sources in `src/` with:

```powershell
python scripts/make_docs.py
```

| PDF | Pages | Contents |
|---|---|---|
| `Nimbus_R7_User_Manual.pdf` | 8 | Safety, specs, setup, maintenance, error codes E1–E9 (§5, pp. 5–6), battery care, contacting support |
| `Nimbus_R7_FAQ.pdf` | 4 | Wi-Fi/app, mapping, battery, warranty & refund FAQs |
| `Nimbus_Warranty_Policy.pdf` | 4 | Coverage periods, exclusions (liquid damage, drops, unauthorised repair), RMA process, what support may **not** promise |
| `Service_Bulletin_SB-07.pdf` | 2 | Newer E5 procedure that contradicts the manual's E5 steps |

## Built-in demo cases

| Case | Where the evidence is |
|---|---|
| Normal fix (E3 side brush) | Manual §5.2, p. 5 |
| Unsupported replacement promise | Warranty Policy §4.5 (p. 3) and §5.2 (p. 4); FAQ §4.2 (p. 4) |
| Liquid damage claim | Warranty Policy §3.1, p. 2 |
| **Conflict**: E5 bumper fault | Manual §5.4 (p. 6) says *tap bumper, hold Power 10 s*; Bulletin SB-07 §2 (p. 1) says *don't do either* |
| **Gap**: error code E12, international warranty | Not covered anywhere (manual lists only E1–E9; policy has no territory clause) |
