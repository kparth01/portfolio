"""v28.9: two-part questions keep both parts; "you"/"it" meaning this assistant; a mid-chat "ok" is not a greeting."""
from app.pipeline.chat import ACK_REPLY, BOT_BUILD_AGAIN, BOT_BUILD_REPLY, BOT_SELF, split_bot_part
from tests.conftest import FakeLLM
from tests.test_v26 import _real_pipeline

FIRST = "He works at Accenture as Team Lead [1]. He led the RAG chatbot team at Accenture [1]."


def test_two_part_question_answers_the_profile_part_and_the_bot_part(keyword_embedder):
    llm = FakeLLM([FIRST, "1. yes\n2. yes"])
    p = _real_pipeline(keyword_embedder, llm)
    r = p.run("Yeah tell me team he led and how he built u", "b1")
    assert "RAG chatbot team" in r.answer and BOT_BUILD_REPLY in r.answer
    assert "team he led" in llm.calls[0][-1]["content"]  # the pipeline got the profile part
    hist = p.history.get("b1")
    assert hist[-2]["content"] == "Yeah tell me team he led and how he built u" and BOT_BUILD_REPLY in hist[-1]["content"]


def test_you_and_it_meaning_this_assistant_get_the_site_answer_not_a_profile_project(keyword_embedder):
    llm = FakeLLM([])  # no model call at all
    p = _real_pipeline(keyword_embedder, llm)
    r = p.run("How did he build you?", "b2")
    assert r.answer == BOT_BUILD_REPLY and r.intent == "about_bot" and not llm.calls
    assert "notification" not in r.answer.lower()
    r = p.run("How he built it", "b2")  # "it" right after the bot answer is still this assistant
    assert r.answer == BOT_BUILD_AGAIN
    for q in ("how he built u", "How was this site built?", "how does this chatbot work", "who made this site"):
        assert BOT_SELF.search(q), q
    for q in ("How did he build the RAG chatbot?", "What has he built up at Accenture?", "Did you build your skills?"):
        assert not BOT_SELF.search(q), q
    assert split_bot_part("how did he build you") == ("", True)
    assert split_bot_part("What does Parth do at Accenture?") == ("What does Parth do at Accenture?", False)


def test_mid_chat_ok_gets_an_acknowledgement_not_a_greeting(keyword_embedder):
    llm = FakeLLM([FIRST, "1. yes\n2. yes"])
    p = _real_pipeline(keyword_embedder, llm)
    p.run("What does Parth do at Accenture?", "b3")
    n = len(llm.calls)
    for msg in ("Ok", "thanks", "Cool", "got it", "ok thanks"):
        r = p.run(msg, "b3")
        assert r.answer == ACK_REPLY and "hello" not in r.answer.lower(), msg
    assert len(llm.calls) == n and len(p.history.get("b3")) == 2  # no model call, and memory is unchanged
    assert p.history.questions("b3") == ["What does Parth do at Accenture?"]
    r = _real_pipeline(keyword_embedder, FakeLLM(["Hi! Ask me about Parth."])).run("Ok", "b4")
    assert r.answer != ACK_REPLY  # at the start of a chat, "ok" stays small talk
