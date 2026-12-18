"""Renders data/resume.md to a styled one/two-page PDF with reportlab (no native deps)."""
from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (HRFlowable, KeepTogether, ListFlowable, ListItem, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from .resume_parser import parse_resume

ACCENT = colors.HexColor("#4f46e5")
INK = colors.HexColor("#111827")
MUTED = colors.HexColor("#6b7280")

S = {
    "name": ParagraphStyle("name", fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=INK),
    "headline": ParagraphStyle("headline", fontName="Helvetica", fontSize=11, leading=14, textColor=ACCENT),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=ACCENT,
                         spaceBefore=9, spaceAfter=3),
    "company": ParagraphStyle("company", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=INK,
                              spaceBefore=5),
    "role": ParagraphStyle("role", fontName="Helvetica-Bold", fontSize=9.5, leading=12, textColor=INK),
    "meta": ParagraphStyle("meta", fontName="Helvetica-Oblique", fontSize=8.5, leading=11, textColor=MUTED,
                           alignment=TA_LEFT),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9, leading=12, textColor=INK),
    "bullet": ParagraphStyle("bullet", fontName="Helvetica", fontSize=8.8, leading=11.5, textColor=INK),
}


def _md_inline(text: str) -> str:
    text = escape(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def _bullets(items: list[str]) -> ListFlowable:
    return ListFlowable(
        [ListItem(Paragraph(_md_inline(i), S["bullet"]), leftIndent=10, value="•") for i in items],
        bulletType="bullet", start="•", leftIndent=10, bulletFontSize=8, bulletColor=ACCENT, spaceBefore=1,
    )


def build_pdf(md_path: Path, pdf_path: Path) -> Path:
    data = parse_resume(md_path.read_text(encoding="utf-8"))
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(pdf_path), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
        title=f"{data['name']} — Resume", author=data["name"],
    )
    story: list = [
        Paragraph(escape(data["name"]), S["name"]),
        Paragraph(escape(data["headline"]), S["headline"]),
        Spacer(1, 4),
        HRFlowable(width="100%", thickness=1.2, color=ACCENT, spaceAfter=4),
        Paragraph("Summary", S["h2"]),
        Paragraph(_md_inline(data["summary"]), S["body"]),
        Paragraph("Experience", S["h2"]),
    ]
    last_company = None
    for r in data["experience"]:
        block = []
        if r["company"] != last_company:
            block.append(Paragraph(escape(r["company"]), S["company"]))
            last_company = r["company"]
        row = Table(
            [[Paragraph(escape(r["role"]), S["role"]),
              Paragraph(escape(f"{r['period']} · {r['location']}"), ParagraphStyle("r", parent=S["meta"], alignment=2))]],
            colWidths=["55%", "45%"],
        )
        row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                 ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                                 ("VALIGN", (0, 0), (-1, -1), "BOTTOM")]))
        block += [row, _bullets(r["bullets"])]
        story.append(KeepTogether(block))

    story.append(Paragraph("Skills", S["h2"]))
    rows = [[Paragraph(f"<b>{escape(cat)}</b>", S["bullet"]), Paragraph(escape(", ".join(items)), S["bullet"])]
            for cat, items in data["skills"].items()]
    t = Table(rows, colWidths=[38 * mm, None])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
    story.append(t)
    story += [Paragraph("Highlights", S["h2"]), _bullets(data["highlights"])]
    doc.build(story)
    return pdf_path
