"""v28: Parth's facts for Q17 (APAC system walk-through) and Q20 (cost and latency); Q18 stays an in-person topic."""
import json
from pathlib import Path

from app.config import get_settings
from app.pipeline.chat import _drop_vacuous_choices, _ensure_examples
from app.rag.chunking import chunk_resume
from app.rag.retrieval import _note_is, note_topics
from app.rag.vectorstore import SearchHit
from tests.test_v26 import _real_pipeline

CHUNKS = [c.to_dict() for c in chunk_resume(get_settings().resume_md.read_text())]


def _note(topic):
    return next(c for c in CHUNKS if _note_is(c, topic))


def test_apac_note_has_parths_models_languages_volume_and_both_design_decisions():
    t = _note("APAC system case study")["text"]
    for fact in ("Whisper large-v3", "GPT-4o-mini", "Cantonese, Mandarin and English", "3K to 5K calls transcribed daily",
                 "message queue (MQ) instead of direct API calls, so processing is asynchronous",
                 "longer than 30 minutes", "processed in parallel", "up to about 2 hours"):
        assert fact in t, fact


def test_cost_and_latency_note_says_reduced_latency_with_no_number():
    t = _note("Cost and latency trade-offs")["text"]
    assert "single LLM" in t and "qwen:7b, a smaller and cheaper model, for intent detection" in t
    assert "GPT-4o for reasoning and tool calling" in t and "reduced latency by 30% and cost by 40%" in t  # v28.1
    assert "qwen:14b" not in t and "GPT-4o-mini" not in t
    assert "Cost and latency" not in _note("Topics Parth covers in person")["text"]


def test_evaluation_stays_an_in_person_topic():
    assert "test set, the metrics" in _note("Evaluation")["text"] and "in person" in _note("Evaluation")["text"]


def test_routing():
    assert note_topics("Cost and latency trade-offs?") == ["Cost and latency trade-offs"]
    assert "APAC system case study" in note_topics("Walk me through a system he designed end to end.")
    assert note_topics("RAG design choices?") == ["RAG design choices"]  # v28.1


def test_walkthrough_always_names_both_design_decisions():
    c = _note("APAC system case study")
    text, _ = _ensure_examples("Walk me through a system he designed end to end.",
                               "Call audio is transcribed by Whisper large-v3 [1]. Parth is happy to go through more "
                               "detail in person [1].", [{"n": 1, "id": c["id"]}], [SearchHit(c, 1.0)])
    assert "message queue (MQ)" in text and "processed in parallel" in text and text.endswith("in person [1].")


def test_named_design_decisions_are_not_dropped_as_vacuous():
    s = "He made two design decisions: a message queue instead of direct API calls, so processing is asynchronous [1]."
    assert _drop_vacuous_choices(s) == s


def test_cost_question_never_gets_i_dont_have_that(keyword_embedder):
    from tests.conftest import FakeLLM

    r = _real_pipeline(keyword_embedder, FakeLLM(["I don't have that in Parth's profile."])).run(
        "Cost and latency trade-offs?", "q20")
    assert "don't have" not in r.answer and "model cascading" in r.answer.lower()
    assert "30%" in r.answer and "40%" in r.answer and "qwen:7b" in r.answer


def test_eval_has_q17_and_q20_checks():
    qs = json.loads((Path(__file__).parents[1] / "eval" / "recruiter_questions.json").read_text())["questions"]
    by = {q["question"]: q for q in qs}
    q17 = by["Walk me through a system he designed end to end."]
    assert q17["min_contains"] >= 3 and "don't have that" in q17["must_not_contain"]
    q20 = by["Cost and latency trade-offs?"]
    assert q20["min_contains"] == 3 and "qwen:14b" in q20["must_not_contain"]


def test_a_copied_note_label_is_removed_from_the_start_of_the_answer(keyword_embedder):
    from tests.conftest import FakeLLM

    llm = FakeLLM(["Cost and latency trade-offs: Model cascading was introduced at Accenture, which reduced latency [1].",
                   "1. yes"])
    r = _real_pipeline(keyword_embedder, llm).run("Cost and latency trade-offs?", "q20b")
    assert not r.answer.lower().startswith("cost and latency trade-offs:")


def test_v28_1_rag_note_names_parths_choices_on_the_rag_chatbot():
    t = _note("RAG design choices")["text"]
    for fact in ("RAG chatbot on Azure for 5K+ active users", "nomic-embed-text as the embedding model",
                 "pgvector as the vector store", "semantic chunking"):
        assert fact in t, fact
    assert "RAG design" not in _note("Topics Parth covers in person")["text"]
    s = "The design choices for the RAG chatbot were nomic-embed-text, pgvector and semantic chunking [1]."
    assert _drop_vacuous_choices(s) == s


def test_v28_1_rag_answer_names_every_choice():
    c = _note("RAG design choices")
    text, _ = _ensure_examples("RAG design choices?", "He used pgvector as the vector store [1].",
                               [{"n": 1, "id": c["id"]}], [SearchHit(c, 1.0)])
    assert "nomic-embed-text" in text and "semantic chunking" in text and text.count("pgvector") == 1


def test_v28_1_todays_facts_are_bot_only_not_on_the_site_or_in_the_pdf():
    from app.resume_parser import parse_resume

    data = parse_resume(get_settings().resume_md.read_text())
    visible = json.dumps({k: v for k, v in data.items() if k != "interview_notes"})
    for fact in ("around 5K users", "Whisper large-v3", "Cantonese", "qwen", "pgvector", "nomic-embed-text",
                 "semantic chunking", "message queue"):
        assert fact not in visible, fact
        assert fact in json.dumps(data["interview_notes"]), fact
    assert note_topics("What production agentic AI has he shipped?") == ["Multi-agent and MCP experience"]
