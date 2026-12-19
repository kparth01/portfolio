"""v24: awards, work authorization from the resume, recruiter question set."""
import json
from pathlib import Path

from app.config import get_settings
from app.rag.chunking import chunk_resume
from app.resume_parser import load_resume


def test_awards_and_work_authorization_are_parsed():
    data = load_resume(get_settings().resume_md)
    names = [a["name"] for a in data["awards"]]
    assert names == ["Winner, AABG Hackathon 2026", "Winner, SEA AWS Ignite Program 2023"]
    assert all("team of 4" in a["description"] for a in data["awards"])
    assert "PM Delivery Intelligence" in data["awards"][0]["description"]
    assert ", ".join(data["work_authorization"]) == "Singapore (Employment Pass), USA (B1/B2 Visa)"


def test_awards_reach_the_chatbot():
    chunks = chunk_resume(get_settings().resume_md.read_text())
    awards = [c for c in chunks if c.section == "Awards"]
    assert awards and "AABG Hackathon 2026" in awards[0].text and "Ignite" in " ".join(c.text for c in awards)
    hack = [c for c in chunks if c.extra.get("agentic") and "hackathon" in c.text.lower()]
    assert hack and "Agentic AI hackathon work" in hack[0].text and "in production" not in hack[0].text
    assert any(c.section == "Work Authorization" and "Employment Pass" in c.text for c in chunks)


def test_question_set_is_well_formed():
    qs = json.loads((Path(__file__).resolve().parents[1] / "eval" / "recruiter_questions.json").read_text())["questions"]
    assert len(qs) >= 40 and {q["category"] for q in qs} == {"recruiter", "hiring_manager", "trap", "live_test_v7", "memory"}  # memory: v28.7
    assert all(q["question"] and q["expect_intent"] for q in qs)


def test_v25_title_is_used_everywhere():
    title = "Team Lead - GenAI & Agentic AI Solutions"
    root = Path(__file__).resolve().parents[2]
    data = load_resume(get_settings().resume_md)
    assert data["title"] == title and data["experience"][0]["role"] == title
    assert "Solution architecture" in data["skills"]["Architecture"]
    html = (root / "frontend" / "index.html").read_text()
    assert html.count(title.replace("&", "&amp;")) >= 5 and "Senior AI Engineer" not in html
    from app.pipeline.prompts import ASSISTANT_INFO
    assert title in ASSISTANT_INFO
