"""v28.8: "tell me more" gives new facts on the same topic, never a repeat of this chat's earlier answers."""
from app.pipeline.chat import NO_NEW, NOTHING_NEW_REPLY, _drop_repeats, is_more_follow_up
from tests.conftest import FakeLLM
from tests.test_v26 import _real_pipeline

FIRST = "He works at Accenture as Team Lead [1]. He led the RAG chatbot team at Accenture [1]."


def test_tell_me_more_drops_repeated_facts_and_keeps_new_ones(keyword_embedder):
    llm = FakeLLM([FIRST, "1. yes\n2. yes",
                   "He led the RAG chatbot team at Accenture [1]. He also built a Whisper and GPT pipeline at Accenture [2].",
                   "1. yes\n2. yes"], rewrite="Tell me more about what Parth does at Accenture")
    p = _real_pipeline(keyword_embedder, llm)
    p.run("What does Parth do at Accenture?", "t1")
    r = p.run("Tell me more about that", "t1")
    prompt = llm.calls[-2][-1]["content"]  # the answer writer's prompt for the follow-up
    assert "do not repeat" in prompt and NO_NEW in prompt
    assert "RAG chatbot team" not in r.answer and "Whisper and GPT pipeline" in r.answer


def test_nothing_new_says_so_instead_of_repeating(keyword_embedder):
    llm = FakeLLM([FIRST, "1. yes\n2. yes", NO_NEW], rewrite="What else does Parth do at Accenture?")
    p = _real_pipeline(keyword_embedder, llm)
    p.run("What does Parth do at Accenture?", "t2")
    r = p.run("What else?", "t2")
    assert r.answer == NOTHING_NEW_REPLY and r.intent == "followup"


def test_detection_and_repeat_filter():
    hist = [{"role": "user", "content": "q"}, {"role": "assistant", "content": FIRST}]
    for q in ("Tell me more", "tell me more about that", "Go deeper", "What else?", "More on that please", "Elaborate"):
        assert is_more_follow_up(q, hist), q
    assert not is_more_follow_up("Tell me more", [])  # nothing earlier to add to
    assert not is_more_follow_up("What does Parth do at Accenture?", hist)
    assert _drop_repeats("He led the RAG chatbot team at Accenture [3]. New fact here [2].", [
        "He led the RAG chatbot team at Accenture."]) == "New fact here [2]."


def test_local_run_repeat_is_dropped_but_the_new_fact_stays():
    told = ["Parth Kansara is currently the Team Lead - GenAI & Agentic AI Solutions at Accenture.",
            "He also leads the team behind a RAG chatbot for 5K+ active users that improves business efficiency by 30%."]
    out = _drop_repeats(
        "Parth led the team behind a RAG knowledge-base chatbot at Accenture for 5K+ active users, improving business "
        "efficiency by 30% [1]. He designed vector-database retrieval for grounded answers, with input and output "
        "guardrails that raised answer accuracy from 45% to 87% [2].", told)
    assert out.startswith("He designed vector-database retrieval") and "5K+" not in out
