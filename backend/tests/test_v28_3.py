"""v28.3: three live-test fixes on v28.2 (Q14, Q17, Q30). Bot behaviour only."""
from app.config import get_settings
from app.pipeline.chat import _clean, _ensure_examples
from app.pipeline.input_guard import WEAKNESS_NOTE
from app.pipeline.prompts import TECH_STACK_QUESTION
from app.rag.chunking import chunk_resume
from app.rag.retrieval import _note_is
from app.rag.vectorstore import SearchHit
from tests.conftest import FakeLLM
from tests.test_v26 import _real_pipeline

CHUNKS = [c.to_dict() for c in chunk_resume(get_settings().resume_md.read_text())]


def test_q14_goes_to_the_answer_writer_and_falls_back_to_highlights_never_not_in_profile(keyword_embedder):
    llm = FakeLLM(["I don't have that in Parth's profile."], intent="evaluative")
    r = _real_pipeline(keyword_embedder, llm).run("Strengths and weaknesses?", "q14")
    steps = [s["step"] for s in r.steps]
    assert "Pitch writer" not in steps and "Answer writer" in steps
    assert "get_highlights" in " ".join(s["detail"] for s in r.steps)
    assert "don't have that" not in r.answer and r.answer.count("[1]") >= 3 and "5K+ active users" in r.answer
    assert r.answer.endswith("On weaknesses, Parth is happy to talk about that in person.") and r.answer.endswith(WEAKNESS_NOTE)
    assert TECH_STACK_QUESTION not in r.answer


def test_q17_walkthrough_includes_daily_volume_and_two_hour_calls():
    c = next(c for c in CHUNKS if _note_is(c, "APAC system case study"))
    text, _ = _ensure_examples("Walk me through a system he designed end to end.",
                               "Whisper large-v3 transcribes the call audio [1]. The system uses a message queue (MQ) "
                               "instead of direct API calls, so processing is asynchronous [1]. Long calls are split into "
                               "small audio chunks processed in parallel [1].", [{"n": 1, "id": c["id"]}], [SearchHit(c, 1.0)])
    assert "3K to 5K calls daily" in text and "up to about 2 hours" in text
    assert text.count("small audio chunks") == 1


def test_exact_duplicate_sentences_are_dropped():
    s = "Calls are split into small audio chunks [1]. He led it [2]. Calls are split into small audio chunks [3]."
    assert _clean(s, False) == "Calls are split into small audio chunks [1]. He led it [2]."


def test_q30_no_mid_answer_stack_question_and_no_filler():
    s = ("He built a multi-agent travel assistant [1], showcasing his proficiency with multi-agent technologies. "
         "What's your tech stack? He led the RAG chatbot team [2]. This demonstrates his deep expertise.")
    out = _clean(s, True)
    assert "tech stack" not in out and "showcasing" not in out and "demonstrates" not in out
    assert out == "He built a multi-agent travel assistant [1]. He led the RAG chatbot team [2]."


def test_q30_adds_one_fit_sentence_before_the_not_in_profile_clause(keyword_embedder):
    llm = FakeLLM(["He built a multi-agent travel assistant at Accenture [1]. What's your tech stack?", "1. yes"],
                  intent="evaluative")
    r = _real_pipeline(keyword_embedder, llm).run(
        "We use Azure OpenAI, LangGraph, Kubernetes and MCP. How does he fit?", "q30")
    a = r.answer
    assert "tech stack" not in a.lower()
    fit = "For your stack, he led the team behind the ReAct-based RAG chatbot on Azure for 5K+ active users"
    assert fit in a and "he built a LangGraph ReAct data agent that calls APIs through MCP" in a
    assert a.index(fit) < a.index("not in Parth's profile") and "Kubernetes" in a
    assert all(s["n"] <= len(r.sources) for s in r.sources)
