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
    """Returns queued responses and records the prompts it received."""

    name = "fake"

    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = []

    def complete(self, messages, temperature=0.0, max_tokens=400):
        self.calls.append(messages)
        return self.responses.pop(0) if self.responses else ""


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
