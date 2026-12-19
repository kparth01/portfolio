"""v27: fixes from Parth's test sheet v7 (8:30 pm retest): Q14, Q22, Q27, Q29, Q30 and one closing line per answer."""
import json
from pathlib import Path

from app.config import get_settings
from app.pipeline.chat import (MENTOR_LINE, STRENGTHS_QUESTION, _drop_vacuous_choices, _one_closing, is_pitch,
                               unlisted_tech)
from app.pipeline.input_guard import WEAKNESS_NOTE
from app.pipeline.prompts import TECH_STACK_QUESTION
from app.rag.chunking import chunk_resume
from tests.test_v26 import _real_pipeline

RESUME = get_settings().resume_md


def _closings(text: str) -> int:
    low = text.lower()
    return low.count("in person") + low.count("in a conversation")


def test_q14_strengths_half_is_answered_as_the_strengths_question_and_only_weaknesses_are_deferred(keyword_embedder):
    from tests.conftest import FakeLLM

    llm = FakeLLM(["He is Team Lead - GenAI & Agentic AI Solutions at Accenture [1].", "1. yes"], intent="evaluative")
    r = _real_pipeline(keyword_embedder, llm).run("Strengths and weaknesses?", "q14")
    asked = [m[-1]["content"] for kind, m in llm.agent_calls if kind == "classify"][0]
    assert STRENGTHS_QUESTION in asked and "weakness" not in asked.lower()
    assert r.grounded and "Accenture [1]" in r.answer
    assert "not in Parth's profile" not in r.answer and "don't have" not in r.answer
    assert r.answer.rstrip().endswith(WEAKNESS_NOTE)  # one closing line, and no tech-stack question after it
    assert TECH_STACK_QUESTION not in r.answer


def test_q14_drops_a_strengths_not_in_profile_sentence_and_keeps_one_closing():
    text = _one_closing(f"He led the APAC system [1]. Parth is happy to go through it in person.\n\n{WEAKNESS_NOTE}",
                        WEAKNESS_NOTE)
    assert text.endswith(WEAKNESS_NOTE) and "in person" not in text and "APAC system [1]." in text


def test_q22_claims_of_unnamed_design_choices_are_dropped():
    text = _drop_vacuous_choices(
        "He designed vector-database retrieval for grounded answers [1]. He made deliberate design choices on "
        "chunking, embeddings, vector store and re-ranking [1]. Parth is happy to go through the details of his RAG "
        "design in person [1].")
    assert "choices" not in text and "vector-database retrieval" in text and text.endswith("in person [1].")
    assert _drop_vacuous_choices("He built the RAG chatbot [1].") == "He built the RAG chatbot [1]."


def test_q22_note_no_longer_lists_rag_components_without_choices():
    note = next(c.text for c in chunk_resume(RESUME.read_text()) if "Topics Parth covers in person" in c.text)
    assert "re-ranking" not in note and "chunking" not in note
    rag = next(c.text for c in chunk_resume(RESUME.read_text()) if "| RAG design choices" in c.text)
    assert "vector-database retrieval" in rag  # v28.1: the RAG facts moved to their own note


def test_q27_keeps_the_mentoring_line_as_the_only_closing():
    text = _one_closing(f"He scaled a team from 1 person to 5 people in India [1]. Parth is happy to discuss his "
                        f"stakeholder management in person [2].\n\n{MENTOR_LINE}", MENTOR_LINE)
    assert text.endswith(MENTOR_LINE) and "stakeholder" not in text and _closings(text) == 1


def test_q29_first_90_days_is_not_a_pitch_but_why_hire_is():
    assert not is_pitch("How would he approach his first 90 days?")
    for q in ("Why should we hire him as a Solution Architect?", "What are Parth's key strengths?",
              "Is he a good fit for our AI team?", "We use Azure OpenAI and MCP. How does he fit?"):
        assert is_pitch(q), q


def test_q29_answer_drops_the_tech_stack_question(keyword_embedder):
    from tests.conftest import FakeLLM

    llm = FakeLLM(["He would ask three questions first, starting with the KPI for the next 30 days at Accenture [1].",
                   "1. yes"], intent="evaluative")
    r = _real_pipeline(keyword_embedder, llm).run("How would he approach his first 90 days?", "q29")
    assert TECH_STACK_QUESTION not in r.answer


def test_q30_unlisted_tool_is_one_short_clause_before_the_closing():
    profile = " ".join(c.text for c in chunk_resume(RESUME.read_text()))
    assert "Kubernetes" in unlisted_tech("We use Azure OpenAI, LangGraph, Kubernetes and MCP. How does he fit?", profile)
    text = _one_closing("He built a LangGraph agent via MCP [1]. Parth is happy to say more in person [1].\n\n"
                        "Kubernetes and Azure OpenAI are not in Parth's profile, so I can't speak to them.")
    assert text.endswith("in person [1].") and text.index("Kubernetes") < text.index("in person")
    assert _closings(text) == 1


def test_one_closing_leaves_single_closing_answers_untouched_and_keeps_the_pitch_question_last():
    single = "Line one [1].\n1. a\n2. b\n\nParth is happy to go through it in person."
    assert _one_closing(single) == single
    two = f"Fact [1]. He covers cost in person.\n\nHe covers RAG details in person.\n\n{TECH_STACK_QUESTION}"
    out = _one_closing(two)
    assert out.endswith(TECH_STACK_QUESTION) and _closings(out) == 1 and "RAG details" in out


def test_eval_has_q14_and_the_v27_checks():
    qs = json.loads((Path(__file__).parents[1] / "eval" / "recruiter_questions.json").read_text())["questions"]
    by = {q["question"]: q for q in qs}
    q14 = by["Strengths and weaknesses?"]
    assert q14.get("min_contains") == 2 and "not in Parth's profile" in q14["must_not_contain"]
    assert "What's your tech stack?" in by["How would he approach his first 90 days?"]["must_not_contain"]
    assert by["RAG design choices?"]["min_contains"] == 3  # v28.1: names nomic-embed-text, pgvector, semantic chunking


def test_every_canned_reply_has_at_most_one_closing_line_and_no_stack_question():
    from app.pipeline import chat
    from app.pipeline.generate import NOT_IN_PROFILE
    from app.pipeline.input_guard import CONTACT_REPLY, TERMS_REPLIES

    for text in [*TERMS_REPLIES.values(), CONTACT_REPLY, NOT_IN_PROFILE, WEAKNESS_NOTE, MENTOR_LINE]:
        assert sum(bool(chat._CLOSING.search(s)) for s in chat._SENTENCE.split(text)) <= 1, text
        assert TECH_STACK_QUESTION not in text


def test_q16_work_chatbot_has_around_5k_users_and_stays_separate_from_the_rag_chatbot():
    text = RESUME.read_text()
    assert "work chatbot, used by around 5K users" in text
    assert "separate from the RAG chatbot and the agentic work chatbot" in text  # not merged


def test_q30_a_sentence_claiming_an_unlisted_tool_is_dropped():
    from app.pipeline.chat import _drop_claims_of

    text = _drop_claims_of("Parth has extensive experience with Azure OpenAI, LangGraph, Kubernetes and MCP [1]. "
                           "He built a LangGraph ReAct data agent that calls APIs through MCP [2].",
                           ["Kubernetes", "Azure OpenAI"])
    assert text == "He built a LangGraph ReAct data agent that calls APIs through MCP [2]."
