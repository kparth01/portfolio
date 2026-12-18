"""Per-request trace of every step the chat agent takes: which model ran, how many tokens went in and out, how long it took.

The trace is returned with every answer (the chat UI shows it under each reply) and written to the log.
TracedLLM / TracedEmbedder wrap the real providers, so any code that calls a model (including the existing
generate and grounding helpers) is counted without knowing about tracing.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass, field
from typing import Callable, Sequence

import numpy as np

from ..providers.base import LLM, Embedder, LLMReply, ProviderError, count_tokens, llm_chat

log = logging.getLogger(__name__)


def model_label(name: str) -> str:
    """'openai:gpt-4o-mini' -> 'gpt-4o-mini', 'local:BAAI/bge-base-en-v1.5' -> 'bge-base-en-v1.5'."""
    return name.split(":", 1)[-1].rsplit("/", 1)[-1] if name else "-"


@dataclass
class Step:
    step: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    ms: int = 0
    detail: str = ""
    estimated: bool = False


@dataclass
class Trace:
    steps: list[Step] = field(default_factory=list)
    listener: Callable[[dict], None] | None = None  # told about each step as it is recorded (streaming)

    def add(self, step: str, model: str, input_tokens: int = 0, output_tokens: int = 0, ms: float = 0.0,
            detail: str = "", estimated: bool = False) -> Step:
        s = Step(step, model, int(input_tokens), int(output_tokens), int(round(ms)), detail[:160], estimated)
        self.steps.append(s)
        if self.listener:
            try:
                self.listener(asdict(s))
            except Exception:  # noqa: BLE001  (a closed stream must not break the answer)
                log.debug("trace listener failed", exc_info=True)
        return s

    def usage(self) -> dict:
        tin = sum(s.input_tokens for s in self.steps)
        tout = sum(s.output_tokens for s in self.steps)
        return {
            "input_tokens": tin,
            "output_tokens": tout,
            "total_tokens": tin + tout,
            "model_calls": sum(1 for s in self.steps if s.model not in ("rules", "index")),
            "ms": sum(s.ms for s in self.steps),
            "estimated": any(s.estimated for s in self.steps),
        }

    def as_list(self) -> list[dict]:
        return [asdict(s) for s in self.steps]

    def log(self, session_id: str, intent: str) -> None:
        u = self.usage()
        log.info("chat trace session=%s intent=%s calls=%d tokens in=%d out=%d total=%d ms=%d",
                 session_id, intent, u["model_calls"], u["input_tokens"], u["output_tokens"], u["total_tokens"], u["ms"])
        for i, s in enumerate(self.steps, start=1):
            log.info("  step %d %-28s model=%-22s in=%-5d out=%-4d ms=%-5d %s",
                     i, s.step, s.model, s.input_tokens, s.output_tokens, s.ms, s.detail)
        log.debug("chat trace json: %s", json.dumps(self.as_list()))


class TracedLLM:
    """LLM proxy that records one trace step per call under the current `label`."""

    def __init__(self, llm: LLM, trace: Trace, label: str = "LLM call"):
        self.llm = llm
        self.trace = trace
        self.label = label
        self.name = llm.name

    def chat(self, messages, temperature: float = 0.0, max_tokens: int = 400, json_mode: bool = False,
             detail: str = "") -> LLMReply:
        t0 = time.perf_counter()
        try:
            reply = llm_chat(self.llm, messages, temperature=temperature, max_tokens=max_tokens, json_mode=json_mode)
        except ProviderError:
            self.trace.add(self.label, model_label(self.llm.name), ms=(time.perf_counter() - t0) * 1000,
                           detail="failed: model error (fallback used)")
            raise
        self.trace.add(self.label, model_label(self.llm.name), reply.input_tokens, reply.output_tokens,
                       (time.perf_counter() - t0) * 1000, detail, reply.estimated)
        return reply

    def complete(self, messages, temperature: float = 0.0, max_tokens: int = 400) -> str:
        return self.chat(messages, temperature, max_tokens).text


class TracedEmbedder:
    """Embedder proxy: records the embedding call with its input-token count (embeddings have no output tokens)."""

    def __init__(self, embedder: Embedder, trace: Trace, label: str = "Embedding"):
        self.embedder = embedder
        self.trace = trace
        self.label = label
        self.name = embedder.name

    def _record(self, texts: Sequence[str], t0: float, detail: str) -> None:
        self.trace.add(self.label, model_label(self.embedder.name), sum(count_tokens(t) for t in texts), 0,
                       (time.perf_counter() - t0) * 1000, detail,
                       estimated=not self.embedder.name.startswith(("openai:", "stub")))

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        t0 = time.perf_counter()
        out = self.embedder.embed(texts)
        self._record(texts, t0, f"{len(texts)} text(s)")
        return out

    def embed_query(self, text: str) -> np.ndarray:
        t0 = time.perf_counter()
        fn = getattr(self.embedder, "embed_query", None)
        out = fn(text) if fn else self.embedder.embed([text])
        self._record([text], t0, "query")
        return out
