"""Heading + bullet aware chunking of resume.md.

Each chunk keeps section / company / role / period metadata and its text is prefixed with
that context so it embeds well. Roles longer than `max_tokens` are split on bullet
boundaries with `overlap_bullets` bullets carried over. Resume roles are short, so most
chunks are one role (~100-300 tokens); a synthetic "career timeline" chunk answers
cross-role questions (companies, dates, total experience).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from ..resume_parser import parse_resume

try:
    import tiktoken

    _ENC = tiktoken.get_encoding("cl100k_base")

    def count_tokens(text: str) -> int:
        return len(_ENC.encode(text))
except Exception:  # noqa: BLE001  (offline / no encoding files)
    def count_tokens(text: str) -> int:
        return int(len(text.split()) * 1.3) + 1


@dataclass
class Chunk:
    id: str
    text: str
    section: str
    company: str = ""
    role: str = ""
    period: str = ""
    location: str = ""
    tokens: int = 0
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def source_label(self) -> str:
        if self.role:
            return f"{self.section} · {self.role} @ {self.company}"
        return self.section


def _pack_bullets(header: str, bullets: list[str], max_tokens: int, overlap: int) -> list[str]:
    """Greedily pack bullets under `header` into texts of at most max_tokens."""
    texts: list[str] = []
    current: list[str] = []
    i = 0
    while i < len(bullets):
        candidate = current + [bullets[i]]
        body = "\n".join(f"- {b}" for b in candidate)
        if current and count_tokens(f"{header}\n{body}") > max_tokens:
            texts.append(header + "\n" + "\n".join(f"- {b}" for b in current))
            current = current[-overlap:] if overlap else []
            # guard against an overlap that alone would overflow forever
            if current and count_tokens(header + "\n- " + current[0] + "\n- " + bullets[i]) > max_tokens:
                current = []
            continue
        current = candidate
        i += 1
    if current or not texts:
        texts.append(header + ("\n" + "\n".join(f"- {b}" for b in current) if current else ""))
    return texts


def _is_current(role: dict) -> bool:
    end = (role.get("end") or role.get("period", "").split("–")[-1]).strip().lower()
    return end in {"present", "current", "now", "today"}


# The US B1/B2 is a business / visitor visa, so it is never described as work authorization.
WORK_AUTH_FACTS = (
    "Parth holds a Singapore Employment Pass, which is his work authorization in Singapore. "
    "He also holds a US B1/B2 visa, a business and visitor visa that does not permit employment in the US. "
    "Visa sponsorship for other countries is something Parth is happy to discuss in person."
)


# extra search words for an Interview Notes chunk's header, so short questions match it (v26.4)
NOTE_KEYWORDS = {
    "Team size and leadership": "leads and mentors engineers, mentoring, people management, team leadership, "
                                "coaching, code reviews",
}


def chunk_resume(markdown: str, max_tokens: int = 450, overlap_bullets: int = 1) -> list[Chunk]:
    data = parse_resume(markdown)
    name = data["name"] or "Parth Kansara"
    chunks: list[Chunk] = []

    def add(text: str, section: str, **meta) -> None:
        chunks.append(Chunk(id=f"c{len(chunks):03d}", text=text, section=section, tokens=count_tokens(text), **meta))

    if data["summary"]:
        header = f"Section: Summary | {name} — {data['headline']}"
        add(f"{header}\n{data['summary']}", "Summary")

    if data.get("awards"):
        bullets = [f"{a['name']}: {a['description']}" for a in data["awards"]]
        for text in _pack_bullets(f"Section: Awards | {name} | awards, hackathon wins and recognition", bullets,
                                  max_tokens, 0):
            add(text, "Awards")

    if data.get("work_authorization"):
        add(f"Section: Work Authorization | {name} | right to work, visas, work passes and sponsorship\n"
            + WORK_AUTH_FACTS, "Work Authorization")

    # recruiter / hiring-manager facts written for the chatbot (not shown on the site or the PDF): one chunk each
    for note in data.get("interview_notes", []):
        topics = NOTE_KEYWORDS.get(note["name"])
        add(f"Section: Interview Notes | {name} | {note['name']}" + (f" | search topics: {topics}" if topics else "")
            + f"\n{note['name']}: {note['description']}", "Interview Notes")

    for r in data["experience"]:
        header = (
            f"Section: Experience | {name} | {r['role']} at {r['company']} | {r['period']}"
            f" | {r['location']}" + (f" | {r['employment']}" if r["employment"] else "")
        )
        if r.get("note"):
            header += f"\n{r['note']}"
        if r.get("featured"):
            header += f"\nKey delivery / impact: {r['featured']['name']}: {r['featured']['description'].replace('**', '')}"
        current = _is_current(r)
        if current:
            # say it in words: "Present" alone embeds poorly against "what is he currently working on / doing now"
            header += (f"\nCurrent role: this is {name}'s current job. He currently works at {r['company']} as "
                       f"{r['role']}; this is what he is working on now.")
        for text in _pack_bullets(header, [b.replace("**", "") for b in r["bullets"]], max_tokens, overlap_bullets):
            add(text, "Experience", company=r["company"], role=r["role"], period=r["period"], location=r["location"],
                extra={"current": True} if current else {})
        # agentic-AI work also gets a chunk of its own, so "agentic" questions retrieve it directly instead of the
        # role's headline deliveries (which the profile does not call agentic)
        for proj in (p for p in r.get("projects", []) if p.get("agentic")):
            add(f"Section: Experience | {name} | {r['role']} at {r['company']} | {r['period']}\n"
                f"{'Agentic AI hackathon work' if 'hackathon' in proj['name'].lower() else 'Agentic AI work in production'}"
                f" ({proj['name']}): {proj['description']}",
                "Experience", company=r["company"], role=r["role"], period=r["period"], location=r["location"],
                extra={"current": True, "agentic": True} if current else {"agentic": True})

    if data["experience"]:
        lines = [f"- {r['role']} at {r['company']}, {r['period']}, {r['location']}"
                 + (" (current role)" if _is_current(r) else "") for r in data["experience"]]
        header = f"Section: Career Timeline | {name} | roles from most recent to earliest"
        for text in _pack_bullets(header, [l[2:] for l in lines], max_tokens, 0):
            add(text, "Career Timeline")

    if data["skills"]:
        bullets = [f"{cat}: {', '.join(items)}" for cat, items in data["skills"].items()]
        for text in _pack_bullets(f"Section: Skills | {name} | technical skills", bullets, max_tokens, overlap_bullets):
            add(text, "Skills")

    background = [f"Education: {name} studied for a {e['detail']}" + (f" ({e['period']})" if e["period"] else "")
                  for e in data.get("education", [])]
    background += [f"Certification: {c}" for c in data.get("certifications", [])]
    if background:
        header = (f"Section: Education & Certifications | {name} | where he studied: university, college degree "
                  "and qualifications; professional certifications")
        for text in _pack_bullets(header, background, max_tokens, 0):
            add(text, "Education & Certifications")

    if data.get("open_source"):
        bullets = []
        for p in data["open_source"]:
            links = ", ".join(f"{l['label']}: {l['url']}" for l in p["links"])
            label = f"{p['name']} (one of his top projects)" if p.get("top") else p["name"]
            bullets.append(f"{label}: {p['description']}" + (f" ({links})" if links else ""))
        for text in _pack_bullets(f"Section: Open Source | {name} | open source / side projects on GitHub and the VS Code Marketplace", bullets,
                                  max_tokens, overlap_bullets):
            add(text, "Open Source")

    if data["highlights"]:
        for text in _pack_bullets(f"Section: Highlights | {name} | key achievements", data["highlights"],
                                  max_tokens, overlap_bullets):
            add(text, "Highlights")

    return chunks
