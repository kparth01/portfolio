"""Parses data/resume.md into a structured dict (used by chunking and the /api/resume endpoint)."""
from __future__ import annotations

import re
from pathlib import Path

_ITALIC_META = re.compile(r"^_(.+)_$")
_SKILL_LINE = re.compile(r"^-\s+\*\*(.+?):\*\*\s*(.+)$")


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


def parse_resume(text: str) -> dict:
    data: dict = {"name": "", "headline": "", "summary": "", "experience": [], "skills": {}, "highlights": []}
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
            continue
        if section == "summary":
            summary_lines.append(line)
        elif section == "experience":
            if line.startswith("### "):
                company = line[4:].strip()
            elif line.startswith("#### "):
                role = {"company": company, "role": line[5:].strip(), "bullets": [], "period": "", "start": "",
                        "end": "", "location": "", "employment": ""}
                data["experience"].append(role)
            elif role is not None and (m := _ITALIC_META.match(line)):
                role.update(_parse_meta(m.group(1)))
            elif role is not None and line.startswith("- "):
                role["bullets"].append(line[2:].strip())
        elif section == "skills":
            if m := _SKILL_LINE.match(line):
                data["skills"][m.group(1).strip()] = [s.strip() for s in m.group(2).split(",") if s.strip()]
        elif section == "highlights":
            if line.startswith("- "):
                data["highlights"].append(line[2:].strip())

    data["summary"] = " ".join(summary_lines)
    all_skills = list(dict.fromkeys(s for group in data["skills"].values() for s in group))
    for r in data["experience"]:
        blob = " ".join(r["bullets"]).lower()
        r["skills"] = [s for s in all_skills if _skill_in(s, blob)]
    return data


_SKILL_ALIASES = {
    "PostgreSQL": ["postgres"],
    "AWS Cloud Migration": ["aws cloud"],
    "Speech-to-Text": ["speech-to-text"],
    "LLMs": ["llm"],
    "Vector Databases": ["vector database"],
    "Hallucination Reduction": ["hallucination"],
    "Sentiment Analysis": ["sentiment"],
    "Intent Extraction": ["intent"],
    "Semantic Search": ["semantic retrieval"],
    "RAG": ["grounded ai", "semantic retrieval"],
    "Batch Jobs": ["batch job"],
    "Code Reviews": ["code review"],
    "Call-Center Analytics": ["call-center"],
    "Notifications": ["notification"],
    "Banking": ["bank"],
    "Transport": ["transport"],
    "CI/CD": ["ci/cd"],
    "Java": ["jdk"],
    "Microservices": ["microservice"],
    "RESTful APIs": ["restful"],
    "AWS Lambda": ["aws lambda"],
    "ReactJS": ["reactjs"],
}


def _skill_in(skill: str, blob: str) -> bool:
    needles = _SKILL_ALIASES.get(skill, [skill.lower()])
    return any(re.search(r"(?<![a-z])" + re.escape(n), blob) for n in needles)


def load_resume(path: Path) -> dict:
    return parse_resume(path.read_text(encoding="utf-8"))
