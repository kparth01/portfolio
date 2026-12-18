"""Renders data/resume.md to a styled PDF with reportlab (no native deps).

Look follows Parth's own resume: a left sidebar with a pink -> purple -> blue gradient carrying the name,
title, summary, skills, education and certification; experience (with per-role projects), open source and
highlights in the main column.
"""
from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, FrameBreak, HRFlowable, KeepTogether,
                                NextPageTemplate, PageTemplate, Paragraph, Spacer, Table, TableStyle)

from .resume_parser import parse_resume

PAGE_W, PAGE_H = A4
SIDEBAR_W = 64 * mm
MARGIN = 10 * mm

PINK = colors.HexColor("#ec4899")
PURPLE = colors.HexColor("#a21caf")
VIOLET = colors.HexColor("#7c3aed")
BLUE = colors.HexColor("#3b82f6")
HEADING = colors.HexColor("#4472c4")  # the blue section headings of the original resume
INK = colors.HexColor("#111827")
MUTED = colors.HexColor("#6b7280")
WHITE = colors.white

S = {
    "side_name": ParagraphStyle("side_name", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=WHITE),
    "side_title": ParagraphStyle("side_title", fontName="Helvetica", fontSize=11, leading=14, textColor=WHITE,
                                 spaceBefore=4),
    "side_h": ParagraphStyle("side_h", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=WHITE,
                             spaceBefore=10, spaceAfter=3),
    "side_body": ParagraphStyle("side_body", fontName="Helvetica", fontSize=8.2, leading=11.2, textColor=WHITE),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=14, leading=17, textColor=HEADING,
                         spaceBefore=4, spaceAfter=4),
    "company": ParagraphStyle("company", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=INK,
                              spaceBefore=6),
    "role": ParagraphStyle("role", fontName="Helvetica-Bold", fontSize=9.4, leading=12, textColor=VIOLET),
    "meta": ParagraphStyle("meta", fontName="Helvetica-Oblique", fontSize=8, leading=10.5, textColor=MUTED, alignment=2),
    "note": ParagraphStyle("note", fontName="Helvetica-Oblique", fontSize=8.2, leading=10.5, textColor=MUTED,
                           spaceAfter=1),
    "item": ParagraphStyle("item", fontName="Helvetica", fontSize=8.4, leading=11, textColor=INK, leftIndent=8,
                           bulletIndent=0, spaceAfter=1.5),
}


def _gradient_sidebar(canv, width: float) -> None:
    canv.saveState()
    p = canv.beginPath()
    p.rect(0, 0, width, PAGE_H)
    canv.clipPath(p, stroke=0, fill=0)
    # bottom-left pink -> purple -> violet -> top blue, like the original resume panel
    canv.linearGradient(0, 0, width * 0.6, PAGE_H, (PINK, PURPLE, VIOLET, BLUE), (0, 0.35, 0.65, 1), extend=True)
    canv.restoreState()


def _first_page(canv, doc) -> None:
    _gradient_sidebar(canv, SIDEBAR_W)


def _later_page(canv, doc) -> None:
    _gradient_sidebar(canv, 4 * mm)
    canv.setFont("Helvetica", 7.5)
    canv.setFillColor(MUTED)
    canv.drawRightString(PAGE_W - MARGIN, 7 * mm, f"Parth Kansara · {doc.page}")


def _inline(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(text))


def _bullet(text: str, style: str = "item") -> Paragraph:
    return Paragraph(text, S[style], bulletText="•")


def build_pdf(md_path: Path, pdf_path: Path) -> Path:
    data = parse_resume(md_path.read_text(encoding="utf-8"))
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    side = Frame(7 * mm, MARGIN, SIDEBAR_W - 14 * mm, PAGE_H - 2 * MARGIN, id="side", showBoundary=0)
    main_x = SIDEBAR_W + 7 * mm
    main = Frame(main_x, MARGIN, PAGE_W - main_x - MARGIN, PAGE_H - 2 * MARGIN, id="main")
    later = Frame(4 * mm + MARGIN, MARGIN + 4 * mm, PAGE_W - 4 * mm - 2 * MARGIN, PAGE_H - 2 * MARGIN - 4 * mm,
                  id="later")
    doc = BaseDocTemplate(str(pdf_path), pagesize=A4, title=f"{data['name']} — Resume", author=data["name"],
                          leftMargin=0, rightMargin=0, topMargin=0, bottomMargin=0)
    doc.addPageTemplates([PageTemplate("first", [side, main], onPage=_first_page),
                          PageTemplate("later", [later], onPage=_later_page)])

    # ---- sidebar (page 1) ----
    story: list = [
        NextPageTemplate("later"),
        Spacer(1, 6 * mm),
        Paragraph(escape(data["name"]), S["side_name"]),
        Paragraph(escape(data["title"]), S["side_title"]),
        Spacer(1, 3),
        HRFlowable(width="70%", thickness=0.8, color=WHITE, hAlign="LEFT", spaceBefore=4, spaceAfter=6),
        Paragraph(_inline(data["summary"]), S["side_body"]),
        Paragraph("SKILLS", S["side_h"]),
    ]
    for cat, items in data["skills"].items():
        story.append(Paragraph(f"<b>{escape(cat)}:</b> {escape(', '.join(items))}", S["side_body"]))
        story.append(Spacer(1, 2))
    story.append(Paragraph("EDUCATION", S["side_h"]))
    story += [_bullet(f"{escape(e['period'])}: {escape(e['detail'])}", "side_body") for e in data["education"]]
    story.append(Paragraph("CERTIFICATIONS", S["side_h"]))
    story += [_bullet(escape(c), "side_body") for c in data["certifications"]]
    if data["contact"]:
        story.append(Paragraph("CONTACT", S["side_h"]))
        for c in data["contact"]:
            value = escape(c["value"])
            if c["href"]:
                value = f'<link href="{escape(c["href"])}" color="white"><u>{value}</u></link>'
            story.append(Paragraph(f"<b>{escape(c['label'])}:</b> {value}", S["side_body"]))
            story.append(Spacer(1, 1.5))
    story.append(FrameBreak())

    # ---- main column ----
    story.append(Paragraph("EXPERIENCE", S["h2"]))
    last_company = None
    for r in data["experience"]:
        block = []
        if r["company"] != last_company:
            block.append(Paragraph(escape(r["company"]), S["company"]))
            last_company = r["company"]
        head = Table(
            [[Paragraph(escape(r["role"]), S["role"]),
              Paragraph(escape(f"{r['period']} · {r['location']}"), S["meta"])]],
            colWidths=["52%", "48%"],
        )
        head.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                  ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                                  ("VALIGN", (0, 0), (-1, -1), "BOTTOM")]))
        block.append(head)
        if r["note"]:
            block.append(Paragraph(escape(r["note"]), S["note"]))
        for p in r["projects"]:
            block.append(_bullet(f"<b>{escape(p['name'])}:</b> {escape(p['description'])}"))
        story.append(KeepTogether(block))

    story += [CondPageBreak(40 * mm), Spacer(1, 4), Paragraph("OPEN SOURCE", S["h2"])]
    for p in data["open_source"]:
        links = " · ".join(f'<link href="{escape(l["url"])}" color="#4472c4">{escape(l["label"])}</link>'
                           for l in p["links"])
        top = ' <font color="#c026d3">(top project)</font>' if p.get("top") else ""
        story.append(_bullet(f"<b>{escape(p['name'])}</b>{top}<b>:</b> {escape(p['description'])}" + (f" {links}" if links else "")))

    story += [Spacer(1, 4), Paragraph("HIGHLIGHTS", S["h2"])]
    story += [_bullet(_inline(h)) for h in data["highlights"]]
    doc.build(story)
    return pdf_path
