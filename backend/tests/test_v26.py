"""v26: per-visitor chat limit, citation renumbering, recruiter answer fixes from the live test sheet."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.api.chat_limit import ChatLimiter, client_ip
from app.config import get_settings
from app.rag.chunking import chunk_resume
from app.rag.vectorstore import SearchHit


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


def test_limiter_allows_30_blocks_the_31st_and_reopens_after_30_minutes():
    clock = Clock()
    lim = ChatLimiter(clock=clock)
    for _ in range(30):
        assert lim.check("1.2.3.4") is None
        clock.t += 5
    reopens = lim.check("1.2.3.4")
    assert reopens == pytest.approx(clock.t + 30 * 60)
    assert lim.check("5.6.7.8") is None  # other visitors are not affected
    clock.t += 29 * 60
    assert lim.check("1.2.3.4") == reopens  # still locked, and the blocked tries are not counted
    clock.t = reopens + 1
    assert lim.check("1.2.3.4") is None


def test_limiter_window_is_rolling():
    clock = Clock()
    lim = ChatLimiter(clock=clock)
    for _ in range(30):
        assert lim.check("ip") is None
        clock.t += 21  # 30 requests over 10.5 minutes: the oldest has left the window by the 31st
    assert lim.check("ip") is None


def _req(headers, peer="10.0.0.5"):
    return SimpleNamespace(headers={k.lower(): v for k, v in headers.items()}, client=SimpleNamespace(host=peer))


def test_client_ip_prefers_railway_real_ip_then_rightmost_public_forwarded_for():
    assert client_ip(_req({"X-Real-IP": "203.0.113.9", "X-Forwarded-For": "1.1.1.1"})) == "203.0.113.9"
    assert client_ip(_req({"X-Forwarded-For": "6.6.6.6, 8.8.4.4, 10.1.2.3"})) == "8.8.4.4"
    assert client_ip(_req({})) == "10.0.0.5"


def test_locked_visitor_gets_429_with_retry_after_and_no_pipeline_call(monkeypatch):
    from fastapi.testclient import TestClient

    from app.api import chat_limit
    from app.main import app

    clock = Clock()
    monkeypatch.setattr(chat_limit, "chat_limiter", ChatLimiter(max_requests=2, clock=clock))
    with TestClient(app) as client:
        calls = []
        pipeline = app.state.services.pipeline
        monkeypatch.setattr(pipeline, "run", lambda *a, **k: calls.append(a) or (_ for _ in ()).throw(RuntimeError))
        h = {"X-Real-IP": "203.0.113.50"}
        chat_limit.chat_limiter.check("203.0.113.50")
        chat_limit.chat_limiter.check("203.0.113.50")
        for path in ("/api/chat", "/api/chat/stream"):
            res = client.post(path, json={"message": "What does Parth do?"}, headers=h)
            assert res.status_code == 429 and int(res.headers["Retry-After"]) == 30 * 60
            assert res.json()["detail"]["reopens_at"] == int(clock.t + 30 * 60)
        assert not calls


def test_citations_are_renumbered_from_one():
    from app.pipeline.chat import renumber_citations

    hits = [SearchHit({"id": f"c{i}", "section": "Experience", "text": "x"}, 0.9) for i in range(1, 6)]
    text, sources = renumber_citations("He led it [3]. He built it [5, 3]. Bad [9].", hits)
    assert text == "He led it [1]. He built it [2, 1]. Bad."
    assert [(s["n"], s["id"]) for s in sources] == [(1, "c3"), (2, "c5")]


def test_unlisted_tech_is_named_plainly_and_notes_keep_the_stack_question_last():
    from app.pipeline.chat import _add_note, unlisted_tech
    from app.pipeline.prompts import TECH_STACK_QUESTION

    profile = " ".join(c.text for c in chunk_resume(get_settings().resume_md.read_text()))
    msg = "We use Azure OpenAI, LangGraph, Kubernetes and MCP. How does he fit?"
    assert unlisted_tech(msg, profile) == ["Kubernetes", "Azure OpenAI"]
    out = _add_note(f"Pitch [1].\n\n{TECH_STACK_QUESTION}", "Kubernetes is not in Parth's profile.")
    assert out.endswith(TECH_STACK_QUESTION) and "Kubernetes" in out


def test_strengths_and_weaknesses_answers_strengths_and_defers_weaknesses():
    from app.pipeline.input_guard import TERMS_REPLIES, asks_strengths_and_weaknesses, check_input

    assert check_input("Strengths and weaknesses?").category == "ok"
    assert asks_strengths_and_weaknesses("What are his strengths and weaknesses?")
    assert check_input("What are his weaknesses?").reason == "weakness"
    visa = check_input("Work authorization and visa sponsorship?")
    assert visa.category == "terms" and visa.reason == "visa"
    assert "not a work permit" in TERMS_REPLIES["visa"] and "work authorization in Singapore" in TERMS_REPLIES["visa"]


def test_fact_chunks_for_the_live_test_questions():
    chunks = chunk_resume(get_settings().resume_md.read_text())
    notes = {c.text.split("\n", 1)[1].split(":", 1)[0]: c.text for c in chunks if c.section == "Interview Notes"}
    assert "Years of experience: 11+ (since July 2014)" in notes["Years of experience"]
    assert "Team Lead - GenAI & Agentic AI Solutions at Accenture Singapore, since Oct 2024" in notes["Current role and title"]
    assert "offshore team from 1 to 5 people" in notes["Team size and leadership"] and "15" not in notes["Team size and leadership"]
    for fact in ("PII redaction", "prompt-injection", "REFUSE, ALLOW or CLARIFY", "OPA-secured"):
        assert fact in notes["Security and data privacy"]
    assert "separate from the RAG chatbot" in notes["APAC system case study"]
    assert "KPI for the next 30 days" in notes["First 90 days"]
    auth = next(c.text for c in chunks if c.section == "Work Authorization")
    assert "does not permit employment" in auth and "work authorization in Singapore" in auth
    assert not any("1 to 15" in c.text or "in India." in c.text for c in chunks)  # v28.4: Cluster Lead, offshore 1 to 5
    ads = " ".join(c.text for c in chunks if c.role == "App Development Specialist")
    assert "As Cluster Lead, scaled an offshore team from 1 to 5 people" in ads and "**" not in ads and "Notification hub on AWS: Managed a team of 3" in ads


def test_output_guard_keeps_the_years_answer():
    from app.pipeline.output_guard import guard_output

    ctx = next(c.text for c in chunk_resume(get_settings().resume_md.read_text()) if "Years of experience:" in c.text)
    out = guard_output("Parth has 11+ years of experience, since July 2014 [1].", ctx)
    assert not out.removed


def test_loose_citations_are_normalised():
    from app.pipeline.output_guard import tidy_citations

    assert tidy_citations("He built it [7 & 8].") == "He built it [7, 8]."


def test_poc_to_production_note_lists_parths_production_examples():
    chunks = chunk_resume(get_settings().resume_md.read_text())
    note = next(c.text for c in chunks if c.section == "Interview Notes" and "| POC to production\n" in c.text)
    for fact in ("APAC GenAI speech analytics system, which he architected and delivered to production",
                 "RAG chatbot on Azure, which he architected and delivered to production",
                 "notification hub on AWS, where he built a team, led it and delivered it to production",
                 "Spring Boot revamp of a transport-industry legacy application"):
        assert fact in note


# ---------------------------------------------------------------- v26.4: leadership questions (live Q27)
def _real_pipeline(keyword_embedder, llm):
    from app.pipeline.chat import ChatPipeline
    from app.pipeline.history import HistoryStore
    from app.rag.retrieval import Retriever
    from app.rag.vectorstore import VectorStore

    chunks = [c.to_dict() for c in chunk_resume(get_settings().resume_md.read_text())]
    store = VectorStore.build(keyword_embedder.embed([c["text"] for c in chunks]), chunks, "keyword")
    return ChatPipeline(Retriever(store, keyword_embedder, 5, 0.30), llm, keyword_embedder, HistoryStore(6))


def test_leadership_note_has_search_keywords_in_its_header_only():
    note = next(c.text for c in chunk_resume(get_settings().resume_md.read_text())
                if c.section == "Interview Notes" and "| Team size and leadership" in c.text.split("\n")[0])
    head, body = note.split("\n", 1)
    assert "leads and mentors engineers, mentoring, people management, team leadership, coaching, code reviews" in head
    assert "coaching" not in body


def test_leadership_question_starts_from_the_leadership_note_and_never_says_not_in_profile(keyword_embedder):
    from tests.conftest import FakeLLM

    # the model gives up ("not in profile") after the agent's steps: the answer comes from the note itself
    llm = FakeLLM(["I don't have that in Parth's profile."])
    r = _real_pipeline(keyword_embedder, llm).run("How does he lead and mentor engineers?", "q27")
    steps = [s["detail"] for s in r.steps if "ReAct step 1" in s["step"]]
    assert steps and "get_note('Team size and leadership')" in steps[0]
    assert r.grounded and "don't have that" not in r.answer
    for fact in ("offshore team from 1 to 5 people", "team of 4 developers", "team of 3 developers", "code reviews"):
        assert fact in r.answer
    assert r.answer.rstrip().endswith("Parth is happy to talk through how he mentors engineers in person.")
    assert "15" not in r.answer and "MSI Global" not in r.answer
    assert r.sources and r.sources[0]["n"] == 1 and r.answer.count("[1]") >= 3


def test_eval_scoring_needs_min_contains():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from ask_questions import score

    q = {"expect_intent": ["profile"], "must_contain_any": ["team of 4", "team of 3", "code reviews"],
         "min_contains": 2, "must_not_contain": ["15"]}
    assert score(q, {"intent": "profile", "answer": "He led a team of 4 and a team of 3."}) == []
    assert score(q, {"intent": "profile", "answer": "He led a team of 4."})
    assert score(q, {"intent": "profile", "answer": "A team of 4, a team of 3 and 15 people."})


def test_eval_items_accept_equivalent_phrasings():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from ask_questions import score

    q = {"expect_intent": ["profile"], "must_contain_any": [["team of 4", "4 developers"], ["code review"]],
         "min_contains": 2, "must_not_contain": []}
    assert score(q, {"intent": "profile", "answer": "4 developers on APAC; code reviews for peers."}) == []


def test_mentoring_line_is_added_by_code_not_written_in_the_note():
    from app.pipeline.chat import MENTOR_LINE

    chunks = chunk_resume(get_settings().resume_md.read_text())
    note = next(c.text for c in chunks if "| Team size and leadership" in c.text.split("\n")[0])
    assert "in person" not in note.split("\n", 1)[1]
    poc = next(c.text for c in chunks if "| POC to production" in c.text.split("\n")[0])
    assert "four production examples are the APAC GenAI system, the RAG chatbot, the notification hub and the Spring Boot" in poc
    assert MENTOR_LINE.endswith("in person.")


# ---------------------------------------------------------------- v26.5
def _note_hit(topic):
    from app.rag.retrieval import _note_is
    chunks = [c.to_dict() for c in chunk_resume(get_settings().resume_md.read_text())]
    return SearchHit(next(c for c in chunks if _note_is(c, topic)), 1.0)


def test_poc_answer_always_names_all_four_examples():
    from app.pipeline.chat import _ensure_examples

    hit = _note_hit("POC to production")
    text, sources = _ensure_examples("How does he take GenAI from POC to production?",
                                     "He delivered the APAC system [1]. He delivered the RAG chatbot [1].",
                                     [{"n": 1, "id": hit.chunk["id"]}], [hit])
    assert "notification hub on AWS to production [1]" in text and "Spring Boot revamp" in text and len(sources) == 1


def test_mentoring_answers_drop_unsupported_claims_and_include_the_apac_team():
    from app.pipeline.chat import _drop_mentoring_claims, _ensure_examples

    text = _drop_mentoring_claims("He scaled a team from 1 person to 5 people in India [1]. "
                                  "He mentors by providing guidance and support [1]. He did code reviews [1].")
    assert "guidance" not in text and "code reviews" in text
    hit = _note_hit("Team size and leadership")
    text, _ = _ensure_examples("How does he lead and mentor engineers?", text, [{"n": 1, "id": hit.chunk["id"]}], [hit])
    assert "team of 4 developers [1]" in text


def test_added_examples_go_before_the_in_person_line():
    from app.pipeline.chat import _ensure_examples

    hit = _note_hit("POC to production")
    text, _ = _ensure_examples("How does he take GenAI from POC to production?",
                               "He delivered the APAC system and the RAG chatbot [1]. Parth is happy to go through "
                               "his process in person [1].", [{"n": 1, "id": hit.chunk["id"]}], [hit])
    assert text.endswith("in person [1].") and text.index("Spring Boot") < text.index("in person")
