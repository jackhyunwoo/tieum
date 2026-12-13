#!/usr/bin/env python3
"""설명서 마크다운 → PDF (reportlab, NanumGothic).

저장소 안에서 설명서를 다시 만들 때 쓴다:
    python docs/build_submission_pdf.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = Path("/workspace/work/fonts")
if not (FONT_DIR / "NanumGothic-Regular.ttf").exists():
    FONT_DIR = ROOT / "docs" / "fonts"
OUT = ROOT / "docs" / "submission" / "설명서-10쪽.pdf"
SRC = ROOT / "docs" / "submission" / "설명서-10쪽.md"

if "--src" in sys.argv:
    SRC = Path(sys.argv[sys.argv.index("--src") + 1])
if "--out" in sys.argv:
    OUT = Path(sys.argv[sys.argv.index("--out") + 1])

pdfmetrics.registerFont(TTFont("Nanum", str(FONT_DIR / "NanumGothic-Regular.ttf")))
pdfmetrics.registerFont(TTFont("NanumBold", str(FONT_DIR / "NanumGothic-Bold.ttf")))
pdfmetrics.registerFontFamily("Nanum", normal="Nanum", bold="NanumBold", italic="Nanum", boldItalic="NanumBold")

INK = colors.HexColor("#14181d")
MUTED = colors.HexColor("#5b6572")
LINE = colors.HexColor("#dfe4ea")
ACCENT = colors.HexColor("#0b5fff")
SOFT = colors.HexColor("#f4f6f9")

H1 = ParagraphStyle("h1", fontName="NanumBold", fontSize=18, leading=24, textColor=INK, spaceAfter=5)
SUB = ParagraphStyle("sub", fontName="Nanum", fontSize=9, leading=14, textColor=MUTED, spaceAfter=2)
H2 = ParagraphStyle("h2", fontName="NanumBold", fontSize=12.5, leading=17, textColor=INK, spaceBefore=10, spaceAfter=4)
H3 = ParagraphStyle("h3", fontName="NanumBold", fontSize=10.6, leading=15, textColor=INK, spaceBefore=7, spaceAfter=2)
BODY = ParagraphStyle("body", fontName="Nanum", fontSize=9.6, leading=15, textColor=INK, spaceAfter=2.8, alignment=TA_LEFT)
BULLET = ParagraphStyle("bullet", parent=BODY, leftIndent=11, bulletIndent=2, spaceAfter=1.6)
QUOTE = ParagraphStyle("quote", parent=BODY, leftIndent=10, textColor=MUTED, borderPadding=4, spaceBefore=2, spaceAfter=5)
CODE = ParagraphStyle("code", fontName="Nanum", fontSize=8, leading=11.4, textColor=colors.HexColor("#22303f"))
CELL = ParagraphStyle("cell", fontName="Nanum", fontSize=8.4, leading=12, textColor=INK)
CELL_H = ParagraphStyle("cellh", fontName="NanumBold", fontSize=8.4, leading=12, textColor=INK)


def inline(text: str) -> str:
    # NanumGothic 에는 U+2212(빠진 기호)가 없어 글리프가 사라진다 — 여백 −110분이 110분으로 보이면 안 된다.
    text = text.replace("\u2212", "-")
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    codes: list[str] = []

    def stash(match: re.Match) -> str:
        codes.append(match.group(1))
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", text)
    text = re.sub(r"\x00(\d+)\x00", lambda m: f'<font color="#0b5fff">{codes[int(m.group(1))]}</font>', text)
    return text


def table_flowable(rows: list[list[str]], width: float) -> Table:
    header, body = rows[0], rows[1:]
    data = [[Paragraph(inline(c), CELL_H) for c in header]]
    for row in body:
        data.append([Paragraph(inline(c), CELL) for c in row])
    cols = len(header)
    weights = []
    for index in range(cols):
        longest = max(len(r[index]) if index < len(r) else 0 for r in rows)
        weights.append(max(longest, 4) ** 0.75)
    total = sum(weights)
    widths = [width * w / total for w in weights]
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SOFT),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, LINE),
                ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def build() -> int:
    width = A4[0] - 36 * mm
    lines = SRC.read_text(encoding="utf-8").splitlines()
    story: list = []
    index = 0
    first_heading = True
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if stripped.startswith("```"):
            block = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                block.append(lines[index])
                index += 1
            story.append(Spacer(1, 2))
            story.append(Preformatted("\n".join(block).replace("\u2212", "-"), CODE, maxLineLength=110))
            story.append(Spacer(1, 6))
            index += 1
            continue

        if stripped.startswith("| "):
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                cells = [c.strip() for c in lines[index].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                index += 1
            if rows:
                story.append(Spacer(1, 3))
                story.append(table_flowable(rows, width))
                story.append(Spacer(1, 7))
            continue

        if stripped.startswith("# "):
            if not first_heading:
                story.append(Spacer(1, 10))
            story.append(Paragraph(inline(stripped[2:]), H1))
            first_heading = False
            index += 1
            continue
        if stripped.startswith("<!--"):
            index += 1
            continue
        if stripped.startswith("### "):
            story.append(Paragraph(inline(stripped[4:]), H3))
            index += 1
            continue
        if stripped.startswith("## "):
            story.append(Paragraph(inline(stripped[3:]), H2))
            index += 1
            continue
        if stripped.startswith("> "):
            story.append(Paragraph(inline(stripped[2:]), QUOTE))
            index += 1
            continue
        if stripped.startswith("- "):
            story.append(Paragraph(inline(stripped[2:]), BULLET, bulletText="•"))
            index += 1
            continue
        if re.match(r"^\d+\.\s", stripped):
            number, _, rest = stripped.partition(". ")
            story.append(Paragraph(inline(rest), BULLET, bulletText=f"{number}."))
            index += 1
            continue
        if stripped == "---":
            story.append(Spacer(1, 8))
            index += 1
            continue
        if not stripped:
            index += 1
            continue
        # 이어지는 줄은 한 문단으로 합친다(마크다운 줄바꿈 = 공백).
        chunk = [stripped]
        index += 1
        while index < len(lines):
            nxt = lines[index].strip()
            if not nxt or nxt[0] in "#|-*>0123456789`" or nxt.startswith("```"):
                break
            chunk.append(nxt)
            index += 1
        story.append(Paragraph(inline(" ".join(chunk)), BODY))

    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=SRC.stem,
        author="팀 틈",
    )

    def footer(canvas, doc_):  # noqa: ANN001
        canvas.saveState()
        canvas.setFont("Nanum", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 9 * mm, "틈 (Tieum) · 2026 LangChain Personal Agent Hackathon")
        canvas.drawRightString(A4[0] - 18 * mm, 9 * mm, f"{doc_.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"built {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(build())
