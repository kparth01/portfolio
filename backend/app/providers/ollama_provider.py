"""Local providers: Ollama (chat + optional embeddings) and sentence-transformers embeddings.

No API keys. Ollama must be running (`ollama serve`, default http://localhost:11434).
"""
from __future__ import annotations

import logging
from typing import Sequence

import httpx
import numpy as np

from .base import LLMReply, Message, ProviderError

log = logging.getLogger(__name__)

# Substrings that identify embedding models in `ollama list`.
EMBEDDING_HINTS = ("embed", "bge", "minilm", "e5-", "gte", "arctic-embed", "mxbai")


def list_ollama_models(base_url: str, timeout: float = 3.0) -> list[str]:
    try:
        resp = httpx.get(f"{base_url}/api/tags", timeout=timeout)
        resp.raise_for_status()
        return [m["name"] for m in resp.json().get("models", [])]
    except Exception as e:  # noqa: BLE001
        raise ProviderError(f"Ollama not reachable at {base_url}: {e}") from e


def find_ollama_embedding_model(models: list[str]) -> str | None:
    return next((m for m in models if any(h in m.lower() for h in EMBEDDING_HINTS)), None)


class OllamaLLM:
    def __init__(self, base_url: str, model: str, timeout: float = 180.0, keep_alive: str = "30m"):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.keep_alive = keep_alive
        self.name = f"ollama:{model}"

    def chat(self, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400,
             json_mode: bool = False) -> LLMReply:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": 4096},
        }
        if json_mode:
            payload["format"] = "json"
        try:
            resp = httpx.post(f"{self.base_url}/api/chat", json=payload, timeout=self.timeout)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"Ollama chat failed: {e}") from e
        return LLMReply((data.get("message", {}).get("content") or "").strip(),
                        int(data.get("prompt_eval_count") or 0), int(data.get("eval_count") or 0))

    def complete(self, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400) -> str:
        return self.chat(messages, temperature, max_tokens).text

    def warm_up(self) -> None:
        """Load the model into memory so the first user question isn't slow."""
        try:
            httpx.post(f"{self.base_url}/api/generate",
                       json={"model": self.model, "prompt": "", "keep_alive": self.keep_alive}, timeout=self.timeout)
        except Exception as e:  # noqa: BLE001
            log.warning("Ollama warm-up failed: %s", e)


class OllamaEmbedder:
    def __init__(self, base_url: str, model: str, timeout: float = 120.0):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.name = f"ollama:{model}"

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        try:
            resp = httpx.post(f"{self.base_url}/api/embed", json={"model": self.model, "input": list(texts)},
                              timeout=self.timeout)
            resp.raise_for_status()
            return np.array(resp.json()["embeddings"], dtype=np.float32)
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"Ollama embedding failed: {e}") from e


# BGE English models expect this instruction on queries (not on passages).
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class SentenceTransformerEmbedder:
    """Local CPU embeddings (default BAAI/bge-base-en-v1.5, 768-d). Model is downloaded once, then cached."""

    def __init__(self, model: str):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as e:
            raise ProviderError(
                "sentence-transformers is not installed: pip install -r backend/requirements-local.txt"
            ) from e
        self.model_name = model
        self.model = SentenceTransformer(model, device="cpu")
        self.name = f"local:{model}"
        self.query_prefix = BGE_QUERY_PREFIX if "bge-" in model.lower() and "-en" in model.lower() else ""

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed([self.query_prefix + text])

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        try:
            return np.asarray(self.model.encode(list(texts), batch_size=32, show_progress_bar=False), dtype=np.float32)
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"Local embedding failed: {e}") from e
