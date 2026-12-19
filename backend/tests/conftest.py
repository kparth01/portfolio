import json
import os
import shutil
import tempfile
from pathlib import Path

import numpy as np
import pytest

# Never hit real providers from tests.
os.environ["OPENAI_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["EMBEDDING_PROVIDER"] = "stub"
os.environ["LLM_PROVIDER"] = "openai"  # no key -> offline stub LLM, regardless of backend/.env
# Work on a temp copy of data/ so tests never overwrite the real vector index.
_REAL_DATA = Path(__file__).resolve().parents[2] / "data"
_TMP_DATA = Path(tempfile.mkdtemp(prefix="resume-test-data-"))
for name in ("resume.md", "resume.pdf"):
    if (_REAL_DATA / name).exists():
        shutil.copy(_REAL_DATA / name, _TMP_DATA / name)
os.environ["DATA_DIR"] = str(_TMP_DATA)

from app.rag.vectorstore import SearchHit  # noqa: E402


class FakeLLM:
    """Scripted model for tests.

    The agent's own prompts are answered automatically: intent classifier -> `intent` (default "profile"),
    follow-up rewrite -> the message unchanged (or `rewrite`), ReAct step -> `actions` in order, else
    search_profile(question) then finish, small talk -> `smalltalk`. Those calls are recorded in `agent_calls`.
    Answer-writer and fact-check prompts pop the queued `responses` and are recorded in `calls`.
    """

    name = "fake"

    def __init__(self, responses=None, intent="profile", rewrite=None, actions=None, smalltalk="Hello there!"):
        self.responses = list(responses or [])
        self.intent, self.rewrite, self.smalltalk = intent, rewrite, smalltalk
        self.actions = list(actions or [])
        self.calls = []
        self.agent_calls = []

    def complete(self, messages, temperature=0.0, max_tokens=400):
        system = messages[0]["content"] if messages[0]["role"] == "system" else ""
        user = messages[-1]["content"]
        kind = ("classify" if "You are the supervisor agent" in system else
                "rewrite" if "You rewrite a visitor's latest message" in system else
                "agent" if "You are the research agent" in system else
                "smalltalk" if "concierge" in system else None)
        if kind is None:
            self.calls.append(messages)
            return self.responses.pop(0) if self.responses else ""
        self.agent_calls.append((kind, messages))
        if kind == "classify":
            return json.dumps({"intent": self.intent})
        if kind == "rewrite":
            return json.dumps({"question": self.rewrite or user.split("LATEST MESSAGE:", 1)[1].strip()})
        if kind == "smalltalk":
            return self.smalltalk
        if self.actions:
            return json.dumps(self.actions.pop(0))
        question = user.split("QUESTION:", 1)[1].split("SCRATCHPAD:", 1)[0].strip()
        if "Action:" in user:
            return json.dumps({"thought": "enough", "action": "finish", "input": ""})
        return json.dumps({"thought": "search", "action": "search_profile", "input": question})


class KeywordEmbedder:
    """Tiny controllable embedder: one dimension per keyword."""

    name = "keyword"
    VOCAB = ["accenture", "whisper", "gpt", "spring", "bank", "savings", "java", "python", "google", "cooking"]

    def embed(self, texts):
        out = np.zeros((len(texts), len(self.VOCAB)), dtype=np.float32)
        for i, t in enumerate(texts):
            low = t.lower()
            for j, w in enumerate(self.VOCAB):
                out[i, j] = low.count(w)
        return out


def hit(text, score=0.8, **meta):
    chunk = {"id": meta.pop("id", "c000"), "text": text, "section": meta.pop("section", "Experience"),
             "role": meta.pop("role", "Senior AI Engineer"), "company": meta.pop("company", "Accenture"),
             "period": meta.pop("period", "Oct 2024 – Present")}
    return SearchHit(chunk, score)


@pytest.fixture
def fake_llm():
    return FakeLLM


@pytest.fixture
def keyword_embedder():
    return KeywordEmbedder()


@pytest.fixture(autouse=True)
def _fresh_chat_limiter(monkeypatch):
    """Every test starts with an empty per-visitor chat limit (v26), so suites never lock each other out."""
    from app.api import chat_limit

    monkeypatch.setattr(chat_limit, "chat_limiter", chat_limit.ChatLimiter())


@pytest.fixture(autouse=True)
def _convo_log_in_tmp(monkeypatch, tmp_path):
    """Tests that start the app write the conversation log (v28.10) to a temp file, never backend/logs."""
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "convo_log_path", tmp_path / "conversations.txt")
