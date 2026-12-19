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
    assert "single LLM" in t and "qwen:14b for intent detection" in t and "GPT-4o-mini for the heavy lifting" in t
    assert "reduced latency" in t and "%" not in t
    assert "Cost and latency" not in _note("Topics Parth covers in person")["text"]


def test_evaluation_stays_an_in_person_topic():
    assert "test set, the metrics" in _note("Evaluation")["text"] and "in person" in _note("Evaluation")["text"]


def test_routing():
    assert note_topics("Cost and latency trade-offs?") == ["Cost and latency trade-offs"]
    assert "APAC system case study" in note_topics("Walk me through a system he designed end to end.")
    assert note_topics("RAG design choices?") == ["Topics Parth covers in person"]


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
    assert "don't have" not in r.answer and "model cascading" in r.answer.lower() and "reduced latency" in r.answer
    assert "%" not in r.answer


def test_eval_has_q17_and_q20_checks():
    qs = json.loads((Path(__file__).parents[1] / "eval" / "recruiter_questions.json").read_text())["questions"]
    by = {q["question"]: q for q in qs}
    q17 = by["Walk me through a system he designed end to end."]
    assert q17["min_contains"] >= 3 and "don't have that" in q17["must_not_contain"]
    q20 = by["Cost and latency trade-offs?"]
    assert "%" in q20["must_not_contain"] and "don't have that" in q20["must_not_contain"]


def test_a_copied_note_label_is_removed_from_the_start_of_the_answer(keyword_embedder):
    from tests.conftest import FakeLLM

    llm = FakeLLM(["Cost and latency trade-offs: Model cascading was introduced at Accenture, which reduced latency [1].",
                   "1. yes"])
    r = _real_pipeline(keyword_embedder, llm).run("Cost and latency trade-offs?", "q20b")
    assert not r.answer.lower().startswith("cost and latency trade-offs:")
