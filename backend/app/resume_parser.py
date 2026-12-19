"""Parses data/resume.md into a structured dict (used by chunking, the PDF and the /api/resume endpoint)."""
from __future__ import annotations

import re
from pathlib import Path

_ITALIC_META = re.compile(r"^_(.+)_$")
_BOLD_LEAD = re.compile(r"^\*\*(.+?):\*\*\s*(.*)$")
_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")


def _parse_meta(line: str) -> dict:
    parts = [p.strip() for p in line.split("·")]
    period = parts[0] if parts else ""
    start, _, end = period.partition("–")
    return {
        "period": period,
        "start": start.strip(),
        "end": end.strip(),
        "location": parts[1] if len(parts) > 1 else "",
        "employment": parts[2] if len(parts) > 2 else "",
    }


def _split_links(text: str) -> tuple[str, list[dict]]:
    links = [{"label": m.group(1), "url": m.group(2)} for m in _LINK.finditer(text)]
    return _LINK.sub("", text).strip(), links


def parse_resume(text: str) -> dict:
    data: dict = {
        "name": "", "headline": "", "title": "", "location": "", "summary": "", "experience": [], "skills": {},
        "education": [], "certifications": [], "open_source": [], "highlights": [], "contact": [], "awards": [], "interview_notes": [],
        "work_authorization": [],
    }
    section = None
    company = None
    role: dict | None = None
    summary_lines: list[str] = []

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            data["name"] = line[2:].strip()
            continue
        if line.startswith("## "):
            section = line[3:].strip().lower()
            continue
        if section is None:
            data["headline"] = line.replace("**", "")
            title, _, location = data["headline"].partition("·")
            data["title"], data["location"] = title.strip(), location.strip()
            continue
        item = line[2:].strip() if line.startswith("- ") else None

        if section == "summary":
            summary_lines.append(line)
        elif section == "experience":
            if line.startswith("### "):
                company = line[4:].strip()
            elif line.startswith("#### "):
                role = {"company": company, "role": line[5:].strip(), "note": "", "featured": None,
                        "projects": [], "bullets": [],
                        "period": "", "start": "", "end": "", "location": "", "employment": ""}
                data["experience"].append(role)
            elif role is None:
                continue
            elif m := _ITALIC_META.match(line):
                role.update(_parse_meta(m.group(1)))
            elif line.startswith("> "):
                # the one featured delivery / impact line shown on the site for this role
                if m := _BOLD_LEAD.match(line[2:].strip()):
                    role["featured"] = {"name": m.group(1).strip(), "description": m.group(2).strip()}
            elif item is not None:
                if m := _BOLD_LEAD.match(item):
                    name = m.group(1).strip()
                    # agentic-AI work gets its own box on the role card (site only; the PDF lists it as a bullet)
                    role["projects"].append({"name": name, "description": m.group(2).strip(),
                                             "agentic": "agentic" in name.lower()})
                    role["bullets"].append(f"{m.group(1).strip()}: {m.group(2).strip()}")
                else:
                    role["bullets"].append(item)
            else:
                role["note"] = (role["note"] + " " + line).strip()
        elif section == "contact" and item is not None:
            if m := _BOLD_LEAD.match(item):
                value, links = _split_links(m.group(2))
                label = m.group(1).strip()
                text = links[0]["label"] if links else value
                href = links[0]["url"] if links else ("mailto:" + value if "@" in value
                                                      else "tel:" + re.sub(r"[^\d+]", "", value) if label.lower() == "phone"
                                                      else "")
                data["contact"].append({"label": label, "value": text, "href": href})
        elif section == "skills" and item is not None:
            if m := _BOLD_LEAD.match(item):
                data["skills"][m.group(1).strip()] = [s.strip() for s in m.group(2).split(",") if s.strip()]
        elif section == "education" and item is not None:
            if m := _BOLD_LEAD.match(item):
                data["education"].append({"period": m.group(1).strip(), "detail": m.group(2).strip()})
            else:
                data["education"].append({"period": "", "detail": item})
        elif section == "certifications" and item is not None:
            data["certifications"].append(item)
        elif section == "open source" and item is not None:
            if m := _BOLD_LEAD.match(item):
                desc, links = _split_links(m.group(2))
                # "Top project." at the start of the description marks one of Parth's top projects
                top = desc.lower().startswith("top project.")
                if top:
                    desc = desc[len("top project."):].strip()
                data["open_source"].append({"name": m.group(1).strip(), "description": desc, "links": links, "top": top})
        elif section == "highlights" and item is not None:
            data["highlights"].append(item)
        elif section == "awards" and item is not None:
            if m := _BOLD_LEAD.match(item):
                data["awards"].append({"name": m.group(1).strip(), "description": m.group(2).strip()})
        elif section == "interview notes" and item is not None:
            if m := _BOLD_LEAD.match(item):
                data["interview_notes"].append({"name": m.group(1).strip(), "description": m.group(2).strip()})
        elif section == "work authorization" and item is not None:
            data["work_authorization"].append(item)

    # top projects first, otherwise in the order written
    data["open_source"].sort(key=lambda p: not p["top"])
    data["summary"] = " ".join(summary_lines)
    all_skills = list(dict.fromkeys(s for group in data["skills"].values() for s in group))
    for r in data["experience"]:
        blob = " ".join(r["bullets"]).lower()
        r["skills"] = [s for s in all_skills if _skill_in(s, blob)]
    return data


# How each skill shows up in experience text (for the per-role skill tags and the Resume page filter).
_SKILL_ALIASES = {
    "OpenAI": ["openai", "gpt"],
    "AWS": ["aws"],
    "Azure": ["azure"],
    "Java": ["java", "jdk", "spring"],
    "React": ["reactjs", "react.js"],  # not "ReAct" (the agent framework)
    "Postgres": ["postgres"],
    "Oracle DB": ["oracle"],
    "MySQL": ["mysql"],
}


def _skill_in(skill: str, blob: str) -> bool:
    needles = _SKILL_ALIASES.get(skill, [skill.lower()])
    return any(re.search(r"(?<![a-z])" + re.escape(n), blob) for n in needles)


def load_resume(path: Path) -> dict:
    return parse_resume(path.read_text(encoding="utf-8"))
