"""Deterministic checks that run before (and override) the LLM reviewer.

They catch the failure modes the assignment cares about without relying on
model judgement:
  * unsupported promises (replacement / refund / free repair)
  * citations that point to sources that were never retrieved
  * answers with no citations at all
  * error codes that appear nowhere in the documentation (no documented fix)
  * weak retrieval (top similarity below threshold)
  * contradictions between documents ("Do not X" in one, "X" in another)
"""
from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel, Field

from app.agents.text import cited_numbers, sentences, short_doc, stems

# A sentence that commits Nimbus to an outcome...
_COMMIT = re.compile(
    r"\b(we|we'll|i|i'll|nimbus|support|you)\b.{0,60}?\b(will|'ll|shall|guarantee[ds]?|are going to|can|get)\b"
    r".{0,60}?\b(send|ship|replace|refund|give|provide|swap|exchange|receive|get)\b",
    re.IGNORECASE,
)
# ...about a remedy support is not allowed to promise.
_REMEDY = re.compile(
    r"\b(new (robot|unit|one|device|vacuum)|replacement|replace (it|your|the)|refund|money back|free (repair|of charge|replacement)|at no cost)\b",
    re.IGNORECASE,
)
_NEGATION = re.compile(r"\b(not|cannot|can't|won't|unable|never|no one|may not|must not|only after|decided|decides|after inspection)\b", re.IGNORECASE)
_PROHIBITION = re.compile(r"\bdo not ([^.]+)", re.IGNORECASE)


class GuardrailReport(BaseModel):
    invalid_citations: list[int] = Field(default_factory=list)
    missing_citations: bool = False
    unsupported_promises: list[str] = Field(default_factory=list)
    unknown_error_codes: list[str] = Field(default_factory=list)
    low_evidence: bool = False
    top_score: float = 0.0
    conflicts: list[str] = Field(default_factory=list)

    @property
    def needs_revision(self) -> bool:
        return bool(self.unsupported_promises or self.invalid_citations or self.missing_citations)

    @property
    def needs_escalation(self) -> bool:
        return bool(self.unknown_error_codes or self.low_evidence or self.conflicts)

    def summary(self) -> list[str]:
        out: list[str] = []
        if self.unsupported_promises:
            out.append(f"Unsupported promise(s): {self.unsupported_promises}")
        if self.invalid_citations:
            out.append(f"Citations to non-retrieved sources: {['S%d' % n for n in self.invalid_citations]}")
        if self.missing_citations:
            out.append("Answer has no citations.")
        if self.unknown_error_codes:
            out.append(f"Error code(s) not documented anywhere: {self.unknown_error_codes}")
        if self.low_evidence:
            out.append(f"Weak retrieval (top score {self.top_score:.2f}).")
        out.extend(f"Conflict: {c}" for c in self.conflicts)
        return out or ["No deterministic issues found."]


def find_unsupported_promises(answer: str) -> list[str]:
    found = []
    for line in answer.splitlines():  # answers are line-structured (steps, bullets)
        clean = re.sub(r"\s*\[S\d+\]", "", line).strip(" -*")
        for sent in sentences(clean):
            if _COMMIT.search(sent) and _REMEDY.search(sent) and not _NEGATION.search(sent):
                found.append(sent.strip())
    return found


def find_conflicts(evidence: list[dict], error_codes: list[str]) -> list[str]:
    """For each error code, compare chunks from different documents that mention it.
    A conflict is a 'Do not X' instruction in one document whose key words appear
    as an instruction in another document about the same error code."""
    conflicts: list[str] = []
    for code in error_codes:
        pat = re.compile(rf"(?<![A-Za-z0-9]){re.escape(code)}(?![A-Za-z0-9])", re.IGNORECASE)
        about = [e for e in evidence if pat.search(f"{e['section']} {e['text']}") or pat.search(e["doc_title"])]
        for a in about:
            for b in about:
                if a["doc"] == b["doc"]:
                    continue
                b_stems = stems(b["text"])
                for m in _PROHIBITION.finditer(a["text"]):
                    key = [s for s in stems(m.group(1)) if len(s) > 2][:4]
                    hits = [k for k in key if k in b_stems]
                    if len(hits) >= 2:
                        msg = (
                            f"{code}: {short_doc(a['doc_title'])} (p. {a['page']}, §{a['section']}) says "
                            f"\"Do not {m.group(1).strip()}\", but {short_doc(b['doc_title'])} "
                            f"(p. {b['page']}, §{b['section']}) instructs it."
                        )
                        if msg not in conflicts:
                            conflicts.append(msg)
    return conflicts


def run_guardrails(
    answer: str,
    evidence: list[dict],
    triage: dict,
    min_score: float,
    index_path: Path | None = None,
    term_lookup=None,
) -> GuardrailReport:
    from app.rag.store import term_in_corpus

    lookup = term_lookup or (lambda t: term_in_corpus(t, index_path))
    cited = cited_numbers(answer)
    top = max((e["score"] for e in evidence), default=0.0)
    return GuardrailReport(
        invalid_citations=sorted(n for n in cited if n < 1 or n > len(evidence)),
        missing_citations=not cited and len(sentences(answer)) > 1,
        unsupported_promises=find_unsupported_promises(answer),
        unknown_error_codes=[c for c in triage.get("error_codes", []) if not lookup(c)],
        low_evidence=top < min_score,
        top_score=top,
        conflicts=find_conflicts(evidence, triage.get("error_codes", [])),
    )
