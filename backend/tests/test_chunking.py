from app.config import get_settings
from app.rag.chunking import _pack_bullets, chunk_resume, count_tokens
from app.resume_parser import parse_resume

RESUME = get_settings().resume_md.read_text(encoding="utf-8")  # temp copy of data/resume.md


def test_parser_extracts_all_roles_with_metadata():
    data = parse_resume(RESUME)
    roles = [(r["company"], r["role"]) for r in data["experience"]]
    assert ("Accenture", "Senior AI Engineer") in roles
    assert ("Standard Chartered Bank", "Sr. Software Developer (Contract)") in roles
    assert ("Aurionpro", "Jr. Software Developer") in roles
    assert len(roles) == 6
    first = data["experience"][0]
    assert first["start"] == "Oct 2024" and first["end"] == "Present"
    assert "Singapore" in first["location"]
    assert "Python" in data["skills"]["Languages"]


def test_masterclass_is_excluded():
    assert "masterclass" not in RESUME.lower()


def test_chunks_carry_section_role_and_period_metadata():
    chunks = chunk_resume(RESUME)
    sections = {c.section for c in chunks}
    assert {"Summary", "Experience", "Skills", "Highlights", "Career Timeline"} <= sections
    exp = [c for c in chunks if c.section == "Experience"]
    assert all(c.company and c.role and c.period for c in exp)
    sai = next(c for c in exp if c.role == "Senior AI Engineer")
    assert "Whisper" in sai.text and "Oct 2024" in sai.text and sai.text.startswith("Section: Experience")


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
