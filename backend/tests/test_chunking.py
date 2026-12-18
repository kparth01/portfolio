from app.config import get_settings
from app.rag.chunking import _pack_bullets, chunk_resume, count_tokens
from app.resume_parser import parse_resume

RESUME = get_settings().resume_md.read_text(encoding="utf-8")  # temp copy of data/resume.md


def test_parser_extracts_all_roles_with_metadata():
    data = parse_resume(RESUME)
    roles = [(r["company"], r["role"]) for r in data["experience"]]
    assert ("Accenture", "Team Lead - GenAI & Agentic AI Solutions") in roles
    assert ("Standard Chartered Bank", "Sr. Software Developer (Contract)") in roles
    assert ("Aurionpro", "Jr. Software Developer") in roles
    assert len(roles) == 6
    first = data["experience"][0]
    assert first["start"] == "Oct 2024" and first["end"] == "Present"
    assert "Singapore" in first["location"]
    assert data["title"] == "Team Lead - GenAI & Agentic AI Solutions" and data["location"] == "Singapore"
    assert list(data["skills"]) == ["AI", "Cloud", "Programming Languages", "Database", "Architecture"]
    assert data["skills"]["Programming Languages"] == ["Python", "Java", "React"]
    assert data["skills"]["AI"] == ["Ollama", "OpenAI", "Whisper", "Deepgram", "ElevenLabs", "Claude"]


def test_parser_reads_projects_notes_and_new_sections():
    data = parse_resume(RESUME)
    sai = data["experience"][0]
    assert sai["note"].startswith("Clients include")
    names = [p["name"] for p in sai["projects"]]
    assert "RAG knowledge-base chatbot" in names and all(p["description"] for p in sai["projects"])
    assert all(r["projects"] for r in data["experience"])
    assert "React" not in sai["skills"]  # "ReAct" agent framework must not tag the React skill
    assert data["education"][0]["period"] == "2010 – 2014"
    assert "University of Mumbai" in data["education"][0]["detail"]
    assert data["certifications"] == ["AWS Certified Cloud Practitioner"]
    oss = {p["name"]: p for p in data["open_source"]}
    names = [p["name"] for p in data["open_source"]]
    # the three top projects come first, in Parth's order; the other GitHub projects follow (reel-maker removed)
    assert names == ["Investment advisor", "Ollama Codex", "Meeting summary assistant", "Job Scout 2",
                     "Multi-agent A2A system", "Travel AI agent system"]
    assert [oss[n]["top"] for n in names] == [True, True, True, False, False, False]
    assert not any(oss[n]["description"].lower().startswith("top project") for n in names)
    assert oss["Meeting summary assistant"]["links"][1] == {
        "label": "Live demo", "url": "https://agentic-ai-meeting-summary-agent-production.up.railway.app/"}
    assert oss["Job Scout 2"]["links"] == [
        {"label": "GitHub", "url": "https://github.com/kparth01/Job_Scout_2"},
        {"label": "Live demo", "url": "https://jobscout2-production.up.railway.app/"},
    ]
    assert oss["Multi-agent A2A system"]["links"] == [{"label": "GitHub", "url": "https://github.com/kparth01/agentic_ai_a2a"}]
    assert oss["Travel AI agent system"]["links"] == [
        {"label": "GitHub", "url": "https://github.com/kparth01/agentic-ai-travel-agent-openai"}]
    assert [l["label"] for l in oss["Investment advisor"]["links"]] == ["GitHub", "Live demo"]
    assert oss["Ollama Codex"]["links"] == [
        {"label": "GitHub", "url": "https://github.com/kparth01/agentic-ai-ollama-copilot"},
        {"label": "VS Code Marketplace", "url": "https://marketplace.visualstudio.com/items?itemName=kparth01.ollama-codex"},
    ]
    assert "[" not in oss["Meeting summary assistant"]["description"]
    # one featured delivery/impact line per role for the site
    assert all(r["featured"] and r["featured"]["name"] and r["featured"]["description"] for r in data["experience"])
    assert data["experience"][0]["featured"]["name"] == "GenAI delivery"


def test_contact_parsed_but_not_indexed_for_chat():
    data = parse_resume(RESUME)
    c = {x["label"]: x for x in data["contact"]}
    assert c["LinkedIn"]["href"] == "https://www.linkedin.com/in/parth-kansara-7ba7b593"
    assert c["LinkedIn"]["value"] == "linkedin.com/in/parth-kansara-7ba7b593"
    assert c["Email"]["href"] == "mailto:kparth01@gmail.com"
    assert c["Phone"]["value"] == "+65-86481539" and c["Phone"]["href"] == "tel:+6586481539"
    text = " ".join(ch.text for ch in chunk_resume(RESUME))
    assert "kparth01@" not in text and "86481539" not in text and "linkedin" not in text.lower()
    assert "Key delivery / impact: GenAI delivery" in text


def test_masterclass_is_excluded():
    assert "masterclass" not in RESUME.lower()


def test_chunks_carry_section_role_and_period_metadata():
    chunks = chunk_resume(RESUME)
    sections = {c.section for c in chunks}
    assert {"Summary", "Experience", "Skills", "Highlights", "Career Timeline", "Education & Certifications",
            "Open Source"} <= sections
    exp = [c for c in chunks if c.section == "Experience"]
    assert all(c.company and c.role and c.period for c in exp)
    sai = next(c for c in exp if c.role == "Team Lead - GenAI & Agentic AI Solutions")
    assert "3 days of manual work" in sai.text and "Oct 2024" in sai.text and sai.text.startswith("Section: Experience")
    assert "RAG knowledge-base chatbot:" in sai.text and "UBS Bank" in sai.text


def test_chunks_respect_max_tokens_and_ids_unique():
    chunks = chunk_resume(RESUME, max_tokens=450)
    assert all(c.tokens <= 450 for c in chunks)
    assert len({c.id for c in chunks}) == len(chunks)


def test_long_role_is_split_on_bullets_with_overlap():
    bullets = [f"Bullet number {i} " + "word " * 40 for i in range(8)]
    texts = _pack_bullets("HEADER", bullets, max_tokens=120, overlap=1)
    assert len(texts) > 1
    assert all(t.startswith("HEADER") for t in texts)
    assert all(count_tokens(t) <= 120 for t in texts)
    # overlap: last bullet of chunk n is first bullet of chunk n+1
    first_last = texts[0].splitlines()[-1]
    assert texts[1].splitlines()[1] == first_last


def test_chunking_is_deterministic():
    assert [c.to_dict() for c in chunk_resume(RESUME)] == [c.to_dict() for c in chunk_resume(RESUME)]


def test_resume_pdf_is_one_a4_page_with_linkedin_roles(tmp_path):
    import re

    from app.config import get_settings
    from app.pdf import build_pdf

    out = build_pdf(get_settings().resume_md, tmp_path / "r.pdf")
    raw = out.read_bytes()
    assert raw.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page[^s]", raw)) == 1  # one page
    assert b"/MediaBox [ 0 0 595.2756 841.8898 ]" in raw  # A4


def test_pdf_background_list_has_no_java_spring():
    from app.pdf import BACKGROUND_POINTS

    assert BACKGROUND_POINTS == ["Generative AI & RAG", "LLM & speech AI", "AWS & Azure cloud",
                                 "Team Lead, go-lives"]


def test_pdf_links_more_on_github_to_profile(tmp_path):
    from app.config import get_settings
    from app.pdf import build_pdf

    raw = build_pdf(get_settings().resume_md, tmp_path / "r.pdf").read_bytes()
    assert b"(https://github.com/kparth01)" in raw  # the "More on GitHub" label's own link
