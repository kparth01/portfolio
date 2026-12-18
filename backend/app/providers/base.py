"""Provider interfaces. Concrete providers: OpenAI, Gemini, and offline stubs."""
from __future__ import annotations

from typing import Protocol, Sequence

import numpy as np

Message = dict  # {"role": "system"|"user"|"assistant", "content": str}


class Embedder(Protocol):
    name: str  # identifies the embedding space, stored with the index

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        """Return float32 array (n, dim). Not necessarily normalised."""


def embed_query(embedder: Embedder, text: str) -> np.ndarray:
    """Embed a search query; uses the embedder's query-specific encoding if it has one (e.g. BGE prefix)."""
    fn = getattr(embedder, "embed_query", None)
    return fn(text) if fn else embedder.embed([text])


class LLM(Protocol):
    name: str

    def complete(self, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400) -> str:
        ...


class Voice(Protocol):
    name: str

    def transcribe(self, audio: bytes, filename: str) -> str:
        ...

    def speak(self, text: str) -> tuple[bytes, str]:
        """Return (audio bytes, mime type)."""


class ProviderError(RuntimeError):
    pass


def l2_normalize(vectors: np.ndarray) -> np.ndarray:
    vectors = np.asarray(vectors, dtype=np.float32)
    if vectors.ndim == 1:
        vectors = vectors[None, :]
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (vectors / norms).astype(np.float32)
