"""Renders data/resume.md to a one-page, two-column A4 PDF with reportlab (no native deps).

Layout follows Parth's Solution Architect resume:
- Header: round-cornered square photo top-left, name in large blue, title in blue-grey, contact details on the
  right, a dotted rule below.
- Two columns split by a dotted red vertical line. Left (~35%): Background (short summary + 2-column bullets),
  Education, Functional and Industry experience side by side, Certifications, Skills (2-column bullets).
  Right: Selected Experience, each role as "Title @ Company [Client]" with the dates right-aligned in red italic,
  then hollow-circle sub-bullets with the key technologies in bold.
- Section headings in dark red bold with a dotted underline; page number bottom right.

Facts come from resume.md (roles, dates, bullets, skills, education, certification, contact). The short lists
below (background points, functional / industry areas, client tags) are condensed from the same resume.
"""
from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, FrameBreak, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

from .resume_parser import parse_resume

PAGE_W, PAGE_H = A4
MARGIN_X = 13 * mm
MARGIN_TOP = 11 * mm
MARGIN_BOTTOM = 12 * mm
HEADER_H = 31 * mm
COL_GAP = 7 * mm
CONTENT_W = PAGE_W - 2 * MARGIN_X
LEFT_W = CONTENT_W * 0.35 - COL_GAP / 2
RIGHT_W = CONTENT_W - LEFT_W - COL_GAP
LEFT_X = MARGIN_X
RIGHT_X = MARGIN_X + LEFT_W + COL_GAP
COLS_TOP = PAGE_H - MARGIN_TOP - HEADER_H

BLUE = colors.HexColor("#1f4e79")
BLUE_GREY = colors.HexColor("#5b7083")
RED = colors.HexColor("#9b1c1c")
RED_LINE = colors.HexColor("#c0392b")
INK = colors.HexColor("#1f2937")
MUTED = colors.HexColor("#6b7280")
RULE = colors.HexColor("#9aa5b1")

PHOTO = Path(__file__).resolve().parents[2] / "data" / "resume-photo.png"

# Hollow-circle bullet glyph: Arial Unicode on macOS (where the PDF is built), DejaVu on Linux, else a plain "o".
_BULLET_FONT, _BULLET = "Helvetica", "o"
for _p in ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
    if Path(_p).exists():
        try:
            pdfmetrics.registerFont(TTFont("BulletFont", _p))
            _BULLET_FONT, _BULLET = "BulletFont", "\u25e6"
            break
        except Exception:  # noqa: BLE001
            pass

S = {
    "name": ParagraphStyle("name", fontName="Helvetica-Bold", fontSize=25, leading=29, textColor=BLUE),
    "title": ParagraphStyle("title", fontName="Helvetica", fontSize=11, leading=14, textColor=BLUE_GREY),
    "contact": ParagraphStyle("contact", fontName="Helvetica", fontSize=8.3, leading=11.5, textColor=INK, alignment=2),
    "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=10.2, leading=12.5, textColor=RED),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=8, leading=10.4, textColor=INK),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=7.8, leading=10, textColor=INK),
    "muted": ParagraphStyle("muted", fontName="Helvetica-Oblique", fontSize=7.6, leading=9.8, textColor=MUTED),
    "role": ParagraphStyle("role", fontName="Helvetica-Bold", fontSize=8.9, leading=11, textColor=INK),
    "dates": ParagraphStyle("dates", fontName="Helvetica-Oblique", fontSize=8, leading=11, textColor=RED, alignment=2),
    "item": ParagraphStyle("item", fontName="Helvetica", fontSize=8.2, leading=10.6, textColor=INK, leftIndent=9,
                           bulletIndent=1, bulletFontName=_BULLET_FONT, bulletFontSize=8.8, spaceAfter=1.4),
    "dot": ParagraphStyle("dot", fontName="Helvetica", fontSize=7.8, leading=10, textColor=INK, leftIndent=7,
                          bulletIndent=0, bulletFontName="Helvetica", bulletFontSize=7.8),
}

GITHUB_PROFILE = "https://github.com/kparth01"
BACKGROUND_POINTS = ["Generative AI & RAG", "LLM & speech AI", "AWS & Azure cloud", "Team Lead, go-lives"]
FUNCTIONAL = ["GenAI & RAG", "Microservices", "Cloud migration", "Solution design", "Team leadership"]
INDUSTRY = ["Banking & finance", "Government", "Consulting", "Transport"]
# PDF-only line under the contact details (not in resume.md, so the site and chatbot don't show it)
WORK_AUTH = "Singapore (Employment Pass), USA (B1/B2 Visa)"  # fallback; resume.md Work Authorization wins
# one-line PDF labels for the resume's awards (full text stays on the site and in the chatbot)
AWARD_SHORT = {
    "Winner, AABG Hackathon 2026": "Winner, AABG Hackathon 2026: agentic AI on AWS",
    "Winner, SEA AWS Ignite Program 2023": "Winner, SEA AWS Ignite Program 2023",
}
CLIENTS = {("Accenture", "Team Lead - GenAI & Agentic AI Solutions"): "Government, UBS Bank",
           ("Aurionpro", "Software Developer"): "via Integro Technology"}

# Key technologies set in bold inside experience bullets (longest first so "Spring Boot" wins over "Spring").
_TECH = sorted([
    "Python", "Java", "Spring Boot", "Spring MVC", "Hibernate", "Whisper", "GPT-4o", "LangChain", "LangGraph",
    "Azure Cloud", "Azure App Services", "Azure Blob Storage", "Azure", "AWS Lambda", "AWS API Gateway", "AWS",
    "SNS", "SQS", "DynamoDB", "ReactJS", "Ant Design", "PostgreSQL", "Cassandra", "Gradle", "Maven", "JPA", "OPA",
    "Camunda", "JUnit", "Mockito", "SonarQube", "JaCoCo", "Jenkins", "GitLab", "Nexus Repository", "RAG", "ReAct",
    "RESTful", "MCP", "HITL", "ChartAgent", "RAG Query Agent", "SGD 500K", "5K+", "40% faster", "team of 3 developers", "3 days", "under 5 minutes", "30%", "45% to 87%", "team of 4 developers", r"JDK \d+(?:\.\d+)?",
], key=len, reverse=True)
_TECH_RE = re.compile(r"(?<![\w-])(" + "|".join(t if "\\" in t else re.escape(t) for t in _TECH) + r")(?!\w)")


class DottedRule(Flowable):
    """Dotted underline for section headings."""

    def __init__(self, width: float, color=RED, space_after: float = 3.5):
        super().__init__()
        self.width, self.color, self.space_after = width, color, space_after

    def wrap(self, *_):
        return self.width, 1.5 + self.space_after

    def draw(self):
        c = self.canv
        c.setStrokeColor(self.color)
        c.setLineWidth(0.8)
        c.setDash(0.8, 1.8)
        c.line(0, self.space_after, self.width, self.space_after)


def _heading(text: str, width: float, space_before: float = 7) -> list:
    return [Spacer(1, space_before), Paragraph(escape(text), S["h"]), DottedRule(width)]


def _bold_tech(text: str) -> str:
    return _TECH_RE.sub(r"<b>\1</b>", escape(text))


def _no_pad(t: Table, extra: list | None = None) -> Table:
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 0)] + (extra or [])))
    return t


def _dot(text: str) -> Paragraph:
    return Paragraph(escape(text), S["dot"], bulletText="\u2022")


def _two_col(items: list[str], width: float) -> Table:
    half = (len(items) + 1) // 2
    left, right = items[:half], items[half:] + [""] * (2 * half - len(items))
    rows = [[_dot(a), _dot(b) if b else ""] for a, b in zip(left, right)]
    return _no_pad(Table(rows, colWidths=[width / 2] * 2),
                   [("RIGHTPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 0.6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0.6)])


def _left_column(data: dict) -> list:
    w = LEFT_W
    # first sentence of the summary ("Sr." / "Jr." are not sentence ends)
    summary = re.split(r"(?<!Sr\.)(?<!Jr\.)(?<=\.)\s", data["summary"], maxsplit=1)[0]
    story = _heading("Background", w, 0)
    story += [Paragraph(escape(summary), S["body"]), Spacer(1, 3), _two_col(BACKGROUND_POINTS, w)]

    if data.get("awards"):
        story += _heading("Awards", w)
        story += [_dot(AWARD_SHORT.get(a["name"], a["name"])) for a in data["awards"]]

    story += _heading("Education", w)
    for e in data["education"]:
        degree, _, place = e["detail"].partition(", ")
        story += [Paragraph(f"<b>{escape(degree)}</b>", S["small"]),
                  Paragraph(escape(place) + (f" · {escape(e['period'])}" if e["period"] else ""), S["muted"])]

    half = (w - 5) / 2
    side = Table([[_heading("Functional", half, 0) + [_dot(x) for x in FUNCTIONAL],
                   _heading("Industry", half, 0) + [_dot(x) for x in INDUSTRY]]],
                 colWidths=[half + 5, half])
    story += [Spacer(1, 7), _no_pad(side, [("RIGHTPADDING", (0, 0), (0, 0), 5)])]

    story += _heading("Certifications", w)
    story += [_dot(c) for c in data["certifications"]]

    story += _heading("Skills", w)
    story.append(_two_col([s for group in data["skills"].values() for s in group], w))

    top = [p for p in data.get("open_source", []) if p.get("top")]
    if top:
        story += _heading("Top Open-Source Projects", w)
        for p in top:
            link = next((l["url"] for l in p["links"] if l["label"] == "GitHub"), "")
            name = f'<link href="{escape(link)}" color="#1f4e79"><b>{escape(p["name"])}</b></link>' if link else \
                f"<b>{escape(p['name'])}</b>"
            desc = re.sub(r"\s*\([^)]*\)", "", p["description"]).split(". ")[0].rstrip(".")
            story.append(Paragraph(f"{name}: {escape(desc)}.", S["dot"], bulletText="\u2022"))
            story.append(Spacer(1, 1.5))
    more = [p for p in data.get("open_source", []) if not p.get("top")]
    if more:  # the rest by name, each linked to GitHub, so the PDF lists the same projects as the site
        names = []
        for p in more:
            link = next((l["url"] for l in p["links"] if l["label"] == "GitHub"), "")
            names.append(f'<link href="{escape(link)}" color="#1f4e79">{escape(p["name"])}</link>' if link
                         else escape(p["name"]))
        label = f'<link href="{GITHUB_PROFILE}" color="#1f4e79"><b>More on GitHub:</b></link>'
        story.append(Paragraph(f"{label} {', '.join(names)}.", S["dot"], bulletText="\u2022"))
    return story


def _right_column(data: dict) -> list:
    w = RIGHT_W
    story = _heading("Selected Experience", w, 0)
    def _dates(r: dict) -> str:
        return f"{r['start']} – {r['end']}" if r.get("start") else r["period"]

    # one date column wide enough for the longest range, so every date stays on one line, right-aligned
    date_w = max(pdfmetrics.stringWidth(_dates(r), "Helvetica-Oblique", S["dates"].fontSize)
                 for r in data["experience"]) + 3
    for i, r in enumerate(data["experience"]):
        client = CLIENTS.get((r["company"], r["role"]))
        line = f"{escape(r['role'])} @ {escape(r['company'])}" + (f" [{escape(client)}]" if client else "")
        dates = _dates(r)
        plain = re.sub(r"<[^>]+>", "", line).replace("&amp;", "&")
        size = S["role"].fontSize  # shrink the role line until it fits on one line beside the dates
        while size > 7.6 and pdfmetrics.stringWidth(plain, "Helvetica-Bold", size) > w - date_w - 2:
            size -= 0.1
        role_style = ParagraphStyle("role_fit", parent=S["role"], fontSize=size, leading=11)
        head = Table([[Paragraph(line, role_style), Paragraph(escape(dates), S["dates"])]],
                     colWidths=[w - date_w, date_w])
        story += [Spacer(1, 0 if i == 0 else 5.5),
                  _no_pad(head, [("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)])]
        for b in r["bullets"]:
            text = re.sub(r"^[^:]{2,60}:\s+", "", b)  # drop the "Label:" lead-in; the tech is bolded instead
            if "**" in text:  # words the resume bolds itself ("As **Cluster Lead**, ..."); no tech bolding inside
                text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(text))
            else:
                text = _bold_tech(text)
            story.append(Paragraph(text, S["item"], bulletText=_BULLET))
    return story


def _draw_page(canv, doc, data: dict) -> None:
    canv.saveState()
    top = PAGE_H - MARGIN_TOP
    photo = 26 * mm
    if PHOTO.exists():
        canv.drawImage(str(PHOTO), MARGIN_X, top - photo, photo, photo, mask="auto")
    x = MARGIN_X + photo + 5 * mm
    name = Paragraph(escape(data["name"]), S["name"])
    name.wrapOn(canv, 110 * mm, 40)
    name.drawOn(canv, x, top - 13 * mm)
    # the title is long, so the location goes on its own line instead of running into Work Authorization
    title = Paragraph(f"{escape(data['title'] or data['headline'])}<br/>{escape(data['location'])}", S["title"])
    title.wrapOn(canv, 80 * mm, 40)
    title.drawOn(canv, x, top - 20 * mm - (title.height - S["title"].leading))

    lines = [f'<link href="{escape(c["href"])}" color="#1f4e79">{escape(c["value"])}</link>'
             for c in data.get("contact", [])]
    auth = ", ".join(data.get("work_authorization") or []) or WORK_AUTH
    first, _, rest = auth.partition(", ")  # break after the Singapore pass, never inside it
    lines.append(f"<b>Work Authorization:</b> {escape(first)},<br/>{escape(rest)}" if rest
                 else f"<b>Work Authorization:</b> {escape(auth)}")
    contact = Paragraph("<br/>".join(lines), S["contact"])
    cw = 72 * mm  # starts right of the title line (which ends near 121 mm)
    _, ch = contact.wrap(cw, 60)
    contact.drawOn(canv, PAGE_W - MARGIN_X - cw, top - 4 * mm - ch)

    canv.setStrokeColor(RULE)  # dotted rule under the header
    canv.setLineWidth(0.9)
    canv.setDash(1, 2)
    rule_y = top - HEADER_H + 3 * mm
    canv.line(MARGIN_X, rule_y, PAGE_W - MARGIN_X, rule_y)

    canv.setStrokeColor(RED_LINE)  # dotted red line between the columns
    canv.setDash(1, 2.2)
    mid = LEFT_X + LEFT_W + COL_GAP / 2
    canv.line(mid, COLS_TOP, mid, MARGIN_BOTTOM + 2 * mm)

    canv.setDash()
    canv.setFont("Helvetica", 7.5)
    canv.setFillColor(MUTED)
    canv.drawRightString(PAGE_W - MARGIN_X, MARGIN_BOTTOM - 5 * mm, str(doc.page))
    canv.restoreState()


def build_pdf(md_path: Path, pdf_path: Path) -> Path:
    data = parse_resume(md_path.read_text(encoding="utf-8"))
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    col_h = COLS_TOP - MARGIN_BOTTOM - 1 * mm
    pad = dict(leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    frames = [Frame(LEFT_X, MARGIN_BOTTOM, LEFT_W, col_h, id="left", **pad),
              Frame(RIGHT_X, MARGIN_BOTTOM, RIGHT_W, col_h, id="right", **pad)]
    doc = BaseDocTemplate(str(pdf_path), pagesize=A4, title=f"{data['name']} – Resume", author=data["name"],
                          leftMargin=MARGIN_X, rightMargin=MARGIN_X, topMargin=MARGIN_TOP, bottomMargin=MARGIN_BOTTOM)
    doc.addPageTemplates([PageTemplate(id="page", frames=frames, onPage=lambda c, d: _draw_page(c, d, data))])
    doc.build(_left_column(data) + [FrameBreak()] + _right_column(data))
    return pdf_path
