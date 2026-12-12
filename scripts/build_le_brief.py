#!/usr/bin/env python
"""Build the one-page law-enforcement brief (PDF) from the /law-enforcement/ page.

    python scripts/build_le_brief.py

The text comes from the elements marked data-brief="..." in site/content/pages/law-enforcement.html,
so the brief says what the page says. Needs reportlab (pip install -e ".[pdf]").
Fails if the brief no longer fits on one page.
"""

from __future__ import annotations

import hashlib
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "site" / "content" / "pages" / "law-enforcement.html"
OUT = ROOT / "docs" / "law-enforcement" / "openosint-law-enforcement-brief.pdf"
PAGE_URL = "https://openosint.tech/law-enforcement/"
EMAIL = "commercial@openosint.tech"
SECURITY_URL = "https://github.com/OpenOSINT/OpenOSINT/blob/main/SECURITY.md"
ACCENT = "#1a5dab"
VOID_TAGS = {"br", "img", "input", "meta", "link", "hr", "source"}
REQUIRED_KEYS = ("what", "self-hosted", "hosted", "access", "case", "leaves")


class BriefParser(HTMLParser):
    """Collect the text of each element carrying data-brief, keyed by its value (one entry per element)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: dict[str, list[str]] = {}
        self._key: str | None = None
        self._depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in VOID_TAGS:
            return
        if self._key is not None:
            self._depth += 1
            return
        key = dict(attrs).get("data-brief")
        if key:
            self._key, self._depth, self._parts = key, 1, []

    def handle_endtag(self, tag: str) -> None:
        if self._key is None or tag in VOID_TAGS:
            return
        self._depth -= 1
        if self._depth == 0:
            text = " ".join("".join(self._parts).split())
            self.blocks.setdefault(self._key, []).append(text)
            self._key = None

    def handle_data(self, data: str) -> None:
        if self._key is not None:
            self._parts.append(data)


def extract(html: str) -> dict[str, list[str]]:
    parser = BriefParser()
    parser.feed(html)
    missing = [k for k in REQUIRED_KEYS if k not in parser.blocks]
    if missing:
        raise SystemExit(f"build_le_brief: no data-brief element for {missing} in {PAGE}")
    return parser.blocks


def fingerprint(blocks: dict[str, list[str]]) -> str:
    """Hash of the page text the brief is built from; stored in the PDF so a test can spot a stale brief.

    ponytail: hashes the text, not the PDF bytes, which change between reportlab versions.
    """
    return "brief-sha256:" + hashlib.sha256(json.dumps(blocks, sort_keys=True).encode()).hexdigest()


def build(blocks: dict[str, list[str]], out: Path) -> int:
    """Write the PDF and return its page count."""
    from xml.sax.saxutils import escape

    from reportlab import rl_config
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

    rl_config.invariant = 1  # no timestamps or random ids: the same page gives the same bytes

    body = ParagraphStyle("body", fontName="Helvetica", fontSize=9.6, leading=13.4, spaceAfter=5)
    h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=19, leading=23, spaceAfter=4)
    sub = ParagraphStyle("sub", parent=body, textColor=HexColor("#555555"), spaceAfter=10)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=8, spaceAfter=4,
                        textColor=HexColor(ACCENT))

    def para(text: str, style: ParagraphStyle = body) -> Paragraph:
        return Paragraph(escape(text), style)

    def bullets(items: list[str]) -> ListFlowable:
        return ListFlowable([ListItem(para(t), leftIndent=12) for t in items], bulletType="bullet",
                            start="•", leftIndent=12, bulletFontSize=8)

    story = [
        para("OpenOSINT for law enforcement and public agencies", h1),
        para(f"One-page brief · {PAGE_URL}", sub),
        para("What it is", h2), *[para(t) for t in blocks["what"]],
        para("Two ways to run it", h2),
        Paragraph("<b>A. Self-hosted.</b> " + escape(blocks["self-hosted"][0]), body),
        Paragraph("<b>B. Hosted Investigator Board.</b> " + escape(blocks["hosted"][0]), body),
        bullets(blocks["access"]),
        para("Case data on the hosted board", h2), *[para(t) for t in blocks["case"]],
        para("What leaves your network", h2), *[para(t) for t in blocks["leaves"]],
        para("Contact", h2),
        bullets([
            f"Agency access: {EMAIL}, subject “Law enforcement access”",
            f"Instructor access: {EMAIL}, subject “Instructor access”",
            f"Security reports: {SECURITY_URL}",
            "Responsible: Tommaso Bertocchi, Trieste, Italy",
        ]),
        Spacer(1, 6),
        para("For authorised research and investigation only. Passive does not mean anonymous.", sub),
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm,
                            bottomMargin=16 * mm, title="OpenOSINT for law enforcement: one-page brief",
                            author="Tommaso Bertocchi", subject=PAGE_URL, keywords=fingerprint(blocks))
    doc.build(story)
    return doc.page


def main() -> int:
    pages = build(extract(PAGE.read_text(encoding="utf-8")), OUT)
    if pages != 1:
        print(f"build_le_brief: the brief runs to {pages} pages; shorten the data-brief text", file=sys.stderr)
        return 1
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
