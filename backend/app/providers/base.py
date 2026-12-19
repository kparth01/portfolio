"""Provider interfaces. Concrete providers: OpenAI, Gemini, and offline stubs."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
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


@dataclass
class LLMReply:
    """One model call: the text plus the tokens it used (estimated when the provider doesn't report them)."""

    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    estimated: bool = False


class LLM(Protocol):
    name: str

    def complete(self, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400) -> str:
        ...


@lru_cache(maxsize=1)
def _encoding():
    try:
        import tiktoken

        return tiktoken.get_encoding("cl100k_base")
    except Exception:  # noqa: BLE001 - no tokenizer available offline: fall back to a character estimate
        return None


def count_tokens(text: str) -> int:
    enc = _encoding()
    return len(enc.encode(text or "", disallowed_special=())) if enc else max(1, len(text or "") // 4)


def llm_chat(llm: LLM, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400,
             json_mode: bool = False) -> LLMReply:
    """Call a model and get its token usage. Providers with a native `chat` report real usage; others are estimated."""
    native = getattr(llm, "chat", None)
    if native is not None:
        return native(messages, temperature=temperature, max_tokens=max_tokens, json_mode=json_mode)
    text = llm.complete(messages, temperature=temperature, max_tokens=max_tokens)
    return LLMReply(text, sum(count_tokens(m.get("content", "")) for m in messages), count_tokens(text), True)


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


def split_for_speech(text: str, max_chars: int = 350) -> list[str]:
    """Split an answer into sentence-aligned pieces of at most ~max_chars, in order (v28.10): a long answer is
    spoken as several short TTS calls instead of one long one that can time out."""
    pieces: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text.strip()):
        sentence = sentence.strip()
        while len(sentence) > max_chars:  # a very long sentence: cut at the last comma or space
            cut = max(sentence.rfind(", ", 0, max_chars), sentence.rfind(" ", 0, max_chars))
            cut = cut if cut > 0 else max_chars
            pieces.append(sentence[:cut + 1].strip())
            sentence = sentence[cut + 1:].strip()
        if not sentence:
            continue
        if pieces and len(pieces[-1]) + 1 + len(sentence) <= max_chars:
            pieces[-1] += " " + sentence
        else:
            pieces.append(sentence)
    return pieces
