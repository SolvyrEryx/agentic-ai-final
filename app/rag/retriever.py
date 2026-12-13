"""Semantic retrieval with light, explainable re-ranking.

score = cosine similarity
        + DOC_TYPE_BOOST if the chunk's document type suits the request category
        + TERM_BOOST     if the chunk contains an exact key term (e.g. error code "E5")
"""
from __future__ import annotations

import re
from pathlib import Path

from app.config import get_settings
from app.llm import LLMClient, get_llm
from app.rag.store import get_collection
from app.schemas import Evidence

DOC_TYPE_BOOST = 0.04
TERM_BOOST = 0.08

# Which document types are most useful for each triage category.
CATEGORY_DOC_TYPES: dict[str, set[str]] = {
    "error_code": {"manual", "bulletin"},
    "hardware": {"manual", "faq"},
    "battery_charging": {"manual", "faq"},
    "connectivity": {"faq", "manual"},
    "warranty_return": {"warranty", "faq"},
    "general": {"manual", "faq"},
}


def _has_term(text: str, term: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", text, re.IGNORECASE) is not None


def retrieve(
    query: str,
    category: str | None = None,
    key_terms: list[str] | None = None,
    top_k: int | None = None,
    llm: LLMClient | None = None,
    path: Path | None = None,
) -> list[Evidence]:
    settings = get_settings()
    top_k = top_k or settings.top_k
    llm = llm or get_llm()
    collection = get_collection(path)
    if collection.count() == 0:
        raise RuntimeError("The vector index is empty. Run: python scripts/ingest.py")

    [qvec] = llm.embed([query], task_type="RETRIEVAL_QUERY")
    res = collection.query(
        query_embeddings=[qvec],
        n_results=min(top_k * 3, collection.count()),
        include=["documents", "metadatas", "distances"],
    )
    preferred = CATEGORY_DOC_TYPES.get(category or "", set())
    terms = [t for t in (key_terms or []) if t]

    results: list[Evidence] = []
    for cid, text, meta, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]):
        score = 1.0 - float(dist)
        if meta.get("doc_type") in preferred:
            score += DOC_TYPE_BOOST
        if any(_has_term(f"{meta.get('section', '')} {text}", t) for t in terms):
            score += TERM_BOOST
        results.append(Evidence(chunk_id=cid, text=text, score=round(score, 4), **meta))

    results.sort(key=lambda e: e.score, reverse=True)
    return results[:top_k]


def merge_evidence(*lists: list[Evidence]) -> list[Evidence]:
    """Union of several retrievals, best score per chunk, sorted."""
    best: dict[str, Evidence] = {}
    for items in lists:
        for ev in items:
            if ev.chunk_id not in best or ev.score > best[ev.chunk_id].score:
                best[ev.chunk_id] = ev
    return sorted(best.values(), key=lambda e: e.score, reverse=True)
