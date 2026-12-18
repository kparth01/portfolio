import httpx
import numpy as np
import pytest

from app.config import get_settings
from app.providers import factory
from app.providers.base import ProviderError, embed_query
from app.providers.ollama_provider import (BGE_QUERY_PREFIX, OllamaEmbedder, OllamaLLM,
                                           find_ollama_embedding_model)
from app.providers.stub import StubLLM


class FakeResp:
    def __init__(self, data, status=200):
        self._data, self.status_code = data, status

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("bad", request=None, response=None)


def test_ollama_llm_posts_chat_and_returns_content(monkeypatch):
    seen = {}

    def fake_post(url, json, timeout):
        seen.update(url=url, body=json)
        return FakeResp({"message": {"content": "  Parth works at Accenture [1].  "}})

    monkeypatch.setattr(httpx, "post", fake_post)
    out = OllamaLLM("http://ollama:11434", "gemma3:4b").complete([{"role": "user", "content": "hi"}], 0.1, 50)
    assert out == "Parth works at Accenture [1]."
    assert seen["url"] == "http://ollama:11434/api/chat"
    assert seen["body"]["model"] == "gemma3:4b" and seen["body"]["stream"] is False
    assert seen["body"]["options"]["num_predict"] == 50


def test_ollama_llm_wraps_errors(monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "post", boom)
    with pytest.raises(ProviderError):
        OllamaLLM("http://x", "m").complete([{"role": "user", "content": "hi"}])


def test_ollama_embedder(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda url, json, timeout: FakeResp({"embeddings": [[1, 0], [0, 1]]}))
    vecs = OllamaEmbedder("http://x", "nomic-embed-text").embed(["a", "b"])
    assert vecs.shape == (2, 2) and vecs.dtype == np.float32


def test_find_embedding_model():
    assert find_ollama_embedding_model(["llama3.2:3b", "nomic-embed-text:latest"]) == "nomic-embed-text:latest"
    assert find_ollama_embedding_model(["llama3.2:3b", "gemma3:4b"]) is None


def test_embed_query_uses_query_encoding_when_available():
    class E:
        name = "e"

        def embed(self, texts):
            return np.array([[len(t)] for t in texts], dtype=np.float32)

        def embed_query(self, text):
            return self.embed([BGE_QUERY_PREFIX + text])

    assert embed_query(E(), "hi")[0, 0] == len(BGE_QUERY_PREFIX) + 2


def test_factory_falls_back_to_stub_when_ollama_down(monkeypatch):
    def down(*a, **k):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "get", down)
    s = get_settings().model_copy(update={"llm_provider": "ollama"})
    assert isinstance(factory.get_llm(s), StubLLM)


def test_factory_falls_back_when_model_missing(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda url, timeout: FakeResp({"models": [{"name": "llama3.2:3b"}]}))
    s = get_settings().model_copy(update={"llm_provider": "ollama", "ollama_chat_model": "gemma3:4b"})
    assert isinstance(factory.get_llm(s), StubLLM)


def test_factory_builds_ollama_llm(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda url, timeout: FakeResp({"models": [{"name": "gemma3:4b"}]}))
    monkeypatch.setattr(OllamaLLM, "warm_up", lambda self: None)
    s = get_settings().model_copy(update={"llm_provider": "ollama", "ollama_chat_model": "gemma3:4b"})
    llm = factory.get_llm(s)
    assert isinstance(llm, OllamaLLM) and llm.name == "ollama:gemma3:4b"
