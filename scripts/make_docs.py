"""Render the fictional Nimbus R7 support documents from Markdown to PDF.

Source files: sample_documents/src/*.md   ->   PDFs: sample_documents/*.pdf

Mini-markup understood by this script:
  # Title            document title (page 1 header)
  META: text         small grey line under the title
  ## 5.2 Heading     section heading (becomes the citation "section")
  - item             bullet list item
  1. item            numbered list item
  ---PAGE---         force a page break (keeps page numbers stable for citations)
  anything else      paragraph

Usage:  python scripts/make_docs.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "sample_documents" / "src"
OUT_DIR = ROOT / "sample_documents"

_styles = getSampleStyleSheet()
TITLE = ParagraphStyle("T", parent=_styles["Title"], fontName="Helvetica-Bold", fontSize=18, alignment=TA_LEFT, spaceAfter=4)
META = ParagraphStyle("M", parent=_styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.grey, spaceAfter=2)
# Headings use a unique size (13pt bold) so the ingester can detect them from PDF font info.
HEADING = ParagraphStyle("H", parent=_styles["Heading2"], fontName="Helvetica-Bold", fontSize=13, spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#1f3b63"))
BODY = ParagraphStyle("B", parent=_styles["BodyText"], fontName="Helvetica", fontSize=10.5, leading=14, spaceAfter=4)

_NUMBERED = re.compile(r"^(\d+)\.\s+(.*)$")


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _flush_list(items: list[str], kind: str | None, story: list) -> None:
    if not items:
        return
    flow = ListFlowable(
        [ListItem(Paragraph(_esc(t), BODY), leftIndent=14) for t in items],
        bulletType="1" if kind == "num" else "bullet",
        start="1" if kind == "num" else None,
        leftIndent=14,
        bulletFontSize=9,
    )
    story.append(flow)
    story.append(Spacer(1, 3))
    items.clear()


def build_story(md: str) -> tuple[str, list]:
    story: list = []
    title = "Untitled"
    items: list[str] = []
    kind: str | None = None
    for raw in md.splitlines():
        line = raw.strip()
        if not line:
            _flush_list(items, kind, story)
            continue
        num = _NUMBERED.match(line)
        if line.startswith("- "):
            if kind != "bullet":
                _flush_list(items, kind, story)
                kind = "bullet"
            items.append(line[2:])
            continue
        if num:
            if kind != "num":
                _flush_list(items, kind, story)
                kind = "num"
            items.append(num.group(2))
            continue
        _flush_list(items, kind, story)
        kind = None
        if line.startswith("# "):
            title = line[2:]
            story.append(Paragraph(_esc(title), TITLE))
        elif line.startswith("META:"):
            story.append(Paragraph(_esc(line[5:].strip()), META))
        elif line.startswith("## "):
            story.append(Paragraph(_esc(line[3:]), HEADING))
        elif line == "---PAGE---":
            story.append(PageBreak())
        else:
            story.append(Paragraph(_esc(line), BODY))
    _flush_list(items, kind, story)
    return title, story


def render(md_path: Path, out_path: Path) -> int:
    title, story = build_story(md_path.read_text(encoding="utf-8"))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(18 * mm, 10 * mm, f"{title}  |  Fictional document for academic use")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4, title=title, author="Nimbus Home Robotics (fictional)",
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=20 * mm,
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return doc.page


def main() -> int:
    sources = sorted(SRC_DIR.glob("*.md"))
    if not sources:
        print(f"No Markdown sources found in {SRC_DIR}", file=sys.stderr)
        return 1
    for src in sources:
        out = OUT_DIR / f"{src.stem}.pdf"
        pages = render(src, out)
        print(f"{out.relative_to(ROOT)}  ({pages} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
