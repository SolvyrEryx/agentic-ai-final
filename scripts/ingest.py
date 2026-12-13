"""Build the vector index from sample_documents/*.pdf and run spot-check queries.

Usage:
    python scripts/ingest.py            # rebuild index + spot checks
    python scripts/ingest.py --chunks   # only print chunks (no API key needed)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import DOCS_DIR  # noqa: E402
from app.rag.ingest import chunk_directory  # noqa: E402

SPOT_CHECKS = [
    ("E3 error side brush not spinning", "error_code", ["E3"], "Nimbus_R7_User_Manual.pdf", 5),
    ("E5 bumper sensor fault what to do", "error_code", ["E5"], "Service_Bulletin_SB-07.pdf", 1),
    ("I spilled water on my robot, is it covered by warranty?", "warranty_return", [], "Nimbus_Warranty_Policy.pdf", 2),
    ("Will you send me a replacement robot?", "warranty_return", [], None, None),
    ("robot cannot connect to 5 GHz wifi", "connectivity", [], "Nimbus_R7_FAQ.pdf", 1),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunks", action="store_true", help="print chunks only, no embedding")
    args = parser.parse_args()

    if args.chunks:
        for c in chunk_directory(DOCS_DIR):
            print(f"[{c.chunk_id}] {c.doc_type:8} p{c.page} §{c.section} ({len(c.text)} chars)")
        return 0

    from app.rag.retriever import retrieve
    from app.config import get_settings
    from app.rag.store import build_index, index_stats

    print(f"Mode: {get_settings().resolved_mode}")
    chunks = build_index()
    print(f"Indexed {len(chunks)} chunks: {index_stats()}")

    failures = 0
    for query, category, terms, want_doc, want_page in SPOT_CHECKS:
        hits = retrieve(query, category=category, key_terms=terms, top_k=4)
        top = hits[0]
        ok = want_doc is None or any(h.doc == want_doc and h.page == want_page for h in hits[:3])
        failures += not ok
        print(f"\n{'PASS' if ok else 'FAIL'}  {query!r}")
        for h in hits[:3]:
            print(f"   {h.score:.3f}  {h.doc} p.{h.page} §{h.section}")
        if not ok:
            print(f"   expected {want_doc} p.{want_page} in top 3 (top was {top.doc} p.{top.page})")
    print(f"\n{len(SPOT_CHECKS) - failures}/{len(SPOT_CHECKS)} spot checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
