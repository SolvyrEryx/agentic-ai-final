"""Run every demo scenario end-to-end and save evidence.

Writes to evidence/<mode>/ :
  SUMMARY.md            expected vs actual route for each scenario
  <scenario>.md         readable transcript: question, agent hand-offs, final answer, citations
  <scenario>.json       raw final state (trace, evidence, drafts, review, guardrails)

Usage:
    python scripts/run_scenarios.py              # uses Gemini if GEMINI_API_KEY is set, else offline mode
    python scripts/run_scenarios.py --offline    # force offline mode
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def to_markdown(sc, result: dict, resolved: dict | None, mode: str, model: str) -> str:
    out = [f"# Scenario {sc.key}: {sc.title}", "",
           f"- **Mode:** {mode} (`{model}`)",
           f"- **Demonstrates:** {sc.demonstrates}",
           f"- **Expected status:** {' / '.join(sc.expected_status)}",
           f"- **Actual status:** {result['status']}" + (f" -> after human review: {resolved['status']}" if resolved else ""),
           "", "## Customer message", "", f"> {sc.query}", "", "## Agent hand-offs", ""]
    final = resolved or result
    for i, t in enumerate(final["trace"], start=1):
        out.append(f"{i}. **{t['agent']}** - {t['action']}: {t['summary']}")
    if result.get("first_draft") and result.get("draft") and result["first_draft"]["answer"] != result["draft"]["answer"]:
        out += ["", "## First draft (rejected by the Policy Reviewer)", "", "```text", result["first_draft"]["answer"], "```"]
    if result.get("review"):
        out += ["", "## Policy Reviewer output (last review)", "", "```json",
                json.dumps(result["review"], indent=2, ensure_ascii=False), "```"]
    if result["status"] == "escalated":
        out += ["", "## Message shown to the customer while escalated", "", result["final_answer"]]
    out += ["", "## Final answer" + (" (after human review)" if resolved else ""), "", final["final_answer"]]
    if final.get("citations"):
        out += ["", "## Citations", ""]
        out += [f"- **[S{c['n']}]** {c['doc_short']} (`{c['doc']}`), page {c['page']}, §{c['section']}" for c in final["citations"]]
    if result.get("evidence"):
        out += ["", "## Retrieved evidence", "", "| # | Document | Page | Section | Score |", "|---|---|---|---|---|"]
        out += [f"| S{i} | {e['doc']} | {e['page']} | {e['section']} | {e['score']:.3f} |"
                for i, e in enumerate(result["evidence"], start=1)]
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="force offline mode")
    args = parser.parse_args()
    if args.offline:
        os.environ["LLM_MODE"] = "offline"

    from langgraph.checkpoint.memory import InMemorySaver

    from app.config import get_settings
    from app.llm import describe
    from app.scenarios import SCENARIOS
    from app.service import SupportService
    from app.tickets import TicketStore

    settings = get_settings()
    tmp = Path(tempfile.mkdtemp())
    svc = SupportService(checkpointer=InMemorySaver(), tickets=TicketStore(tmp / "tickets.json"))
    mode, model = svc.mode, describe(svc.llm)
    out_dir = ROOT / "evidence" / mode
    out_dir.mkdir(parents=True, exist_ok=True)

    rows, failures = [], 0
    for sc in SCENARIOS:
        result = svc.ask(sc.query, demo_overpromise=sc.demo_overpromise)
        resolved = None
        if result["awaiting_human"] and sc.human_decision:
            d = sc.human_decision
            resolved = svc.resolve(result["thread_id"], d["action"], d["reviewer"], d.get("text", ""))
        ok = result["status"] in sc.expected_status
        failures += not ok
        cites = (resolved or result).get("citations", [])
        rows.append(f"| {sc.key} | {sc.title} | {' / '.join(sc.expected_status)} | {result['status']}"
                    f"{' -> ' + resolved['status'] if resolved else ''} | {len(cites)} | {'PASS' if ok else 'FAIL'} |")
        (out_dir / f"{sc.key}.md").write_text(to_markdown(sc, result, resolved, mode, model), encoding="utf-8")
        (out_dir / f"{sc.key}.json").write_text(
            json.dumps({"scenario": sc.key, "result": {k: v for k, v in result.items() if k != "__interrupt__"},
                        "after_human_review": {k: v for k, v in (resolved or {}).items() if k != "__interrupt__"} or None},
                       indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        print(f"{'PASS' if ok else 'FAIL'}  {sc.key:28} {result['status']}" + (f" -> {resolved['status']}" if resolved else ""))

    summary = [f"# Scenario run summary ({mode} mode)", "",
               f"- Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
               f"- Models: `{model}`",
               f"- Max reviewer revisions: {settings.max_revisions}", "",
               "| Scenario | Title | Expected | Actual | Citations in final answer | Result |",
               "|---|---|---|---|---|---|", *rows, "",
               f"**{len(SCENARIOS) - failures}/{len(SCENARIOS)} scenarios took the expected route.**", ""]
    (out_dir / "SUMMARY.md").write_text("\n".join(summary), encoding="utf-8")
    print(f"\nEvidence written to {out_dir.relative_to(ROOT)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
