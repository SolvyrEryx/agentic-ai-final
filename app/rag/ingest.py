"""PDF -> page/section-aware chunks.

Section headings are detected from PDF font information (bold, ~13 pt), so every
chunk knows its document, page number and section for citations. A section that
continues onto the next page keeps its heading.
"""
from __future__ import annotations

import re
from pathlib import Path

import pymupdf

from app.schemas import Chunk

HEADING_SIZE = 13.0
MIN_BODY_SIZE = 9.0        # drops the 8 pt footer and the META lines
MAX_CHARS = 900
OVERLAP_LINES = 1

_DOC_TYPES = (
    ("warranty", "warranty"),
    ("faq", "faq"),
    ("bulletin", "bulletin"),
    ("manual", "manual"),
)


def doc_type_for(name: str) -> str:
    lower = name.lower()
    for needle, kind in _DOC_TYPES:
        if needle in lower:
            return kind
    return "other"


def _page_lines(page: pymupdf.Page) -> list[tuple[str, bool]]:
    """Return (text, is_heading) for each visual line on the page, top to bottom."""
    out: list[tuple[str, bool]] = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip()]
            if not spans:
                continue
            size = max(s["size"] for s in spans)
            if size < MIN_BODY_SIZE or size > 16:  # footer/meta or document title
                continue
            text = " ".join(s["text"].strip() for s in spans)
            is_heading = abs(size - HEADING_SIZE) < 0.6 and all("Bold" in s["font"] for s in spans)
            out.append((text, is_heading))
    return out


def _split(lines: list[str]) -> list[str]:
    """Pack lines into chunks of at most MAX_CHARS, overlapping by one line."""
    chunks: list[str] = []
    current: list[str] = []
    for line in lines:
        if current and len(" ".join(current)) + len(line) > MAX_CHARS:
            chunks.append(" ".join(current))
            current = current[-OVERLAP_LINES:] if OVERLAP_LINES else []
        current.append(line)
    if current:
        chunks.append(" ".join(current))
    return chunks


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def chunk_pdf(path: Path) -> list[Chunk]:
    doc = pymupdf.open(path)
    title = (doc.metadata or {}).get("title") or path.stem.replace("_", " ")
    kind = doc_type_for(path.name)
    chunks: list[Chunk] = []
    section = "Introduction"

    for page_no, page in enumerate(doc, start=1):
        # Group this page's lines by the section they belong to.
        groups: list[tuple[str, list[str]]] = []
        for text, is_heading in _page_lines(page):
            if is_heading:
                section = _clean(text)
                groups.append((section, []))
            else:
                if not groups or groups[-1][0] != section:
                    groups.append((section, []))
                groups[-1][1].append(text)

        for sec, lines in groups:
            if not lines:
                continue
            for i, body in enumerate(_split(lines)):
                chunks.append(
                    Chunk(
                        chunk_id=f"{path.stem}-p{page_no}-{len(chunks)}",
                        doc=path.name,
                        doc_title=title,
                        doc_type=kind,
                        page=page_no,
                        section=sec if i == 0 else f"{sec} (cont.)",
                        text=_clean(body),
                    )
                )
    doc.close()
    return chunks


def chunk_directory(directory: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for pdf in sorted(directory.glob("*.pdf")):
        chunks.extend(chunk_pdf(pdf))
    return chunks
