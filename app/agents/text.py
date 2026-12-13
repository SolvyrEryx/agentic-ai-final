"""Small text utilities shared by agents and guardrails."""
from __future__ import annotations

import re

from app.offline import _stem, tokens

_STEP_SPLIT = re.compile(r"\s(?=\d{1,2} [A-Z])")
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"(])")
CITE_RE = re.compile(r"\[S(\d+)\]")


def stems(text: str) -> set[str]:
    return {_stem(t) for t in tokens(text)}


def split_steps(text: str) -> tuple[str, list[str]]:
    """Split 'Intro. 1 Do this. 2 Do that.' into ('Intro.', ['Do this.', 'Do that.'])."""
    parts = _STEP_SPLIT.split(text)
    if len(parts) < 3:  # need at least two numbered steps to call it a procedure
        return text, []
    intro, steps = parts[0], parts[1:]
    if re.match(r"\d{1,2} [A-Z]", intro):
        steps, intro = parts, ""
    return intro.strip(), [re.sub(r"^\d{1,2} ", "", s).strip() for s in steps]


def sentences(text: str) -> list[str]:
    out: list[str] = []
    for part in text.split("•"):  # PDF bullet glyphs separate list items
        out += [s.strip(" :") for s in _SENT_SPLIT.split(part) if s.strip(" :")]
    return out


def relevance(sentence: str, query_stems: set[str]) -> int:
    return len(stems(sentence) & query_stems)


def cited_numbers(text: str) -> set[int]:
    return {int(n) for n in CITE_RE.findall(text)}


def short_doc(doc_title: str) -> str:
    """'Nimbus R7 Robot Vacuum - User Manual' -> 'User Manual'; 'Service Bulletin SB-07 - ...' -> 'Service Bulletin SB-07'."""
    parts = doc_title.split(" - ")
    for part in parts:
        if re.search(r"Manual|Bulletin|Policy|Questions|FAQ", part):
            return "FAQ" if "Questions" in part else part.strip()
    return parts[-1].strip()
