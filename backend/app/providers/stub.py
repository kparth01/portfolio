"""Offline providers used when no API keys are configured (and in tests).

StubEmbedder: deterministic signed feature hashing over word unigrams/bigrams.
StubLLM: extractive answers + lexical-overlap judge, so the full pipeline runs
without network access. Quality is obviously lower than a real model.
"""
from __future__ import annotations

import hashlib
import re
from typing import Sequence

import numpy as np

from .base import Message

_TOKEN = re.compile(r"[a-z0-9][a-z0-9+#.\-]*")
STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "by", "at", "as", "is",
    "are", "was", "were", "be", "been", "it", "its", "this", "that", "what", "which", "who", "how",
    "does", "do", "did", "has", "have", "had", "he", "his", "him", "she", "her", "they", "their",
    "from", "about", "can", "tell", "me", "you", "your", "parth", "kansara", "s", "i", "using",
    "used", "use", "any", "some", "into", "than", "more", "such",
}


def tokenize(text: str) -> list[str]:
    toks = []
    for t in _TOKEN.findall(text.lower()):
        t = t.strip(".-")
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        if t:
            toks.append(t)
    return toks


def content_tokens(text: str) -> list[str]:
    return [t for t in tokenize(text) if t not in STOPWORDS]


def _hash(token: str) -> int:
    return int.from_bytes(hashlib.md5(token.encode()).digest()[:8], "little")


class StubEmbedder:
    def __init__(self, dim: int = 4096):
        self.dim = dim
        self.name = f"stub-hash-{dim}"

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, text in enumerate(texts):
            toks = content_tokens(text)
            feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
            for f in feats:
                h = _hash(f)
                out[i, h % self.dim] += 1.0 if (h >> 32) & 1 else -1.0
        return out


def _overlap(a: str, b: str) -> float:
    ta = set(content_tokens(a))
    if not ta:
        return 0.0
    return len(ta & set(content_tokens(b))) / len(ta)


class StubLLM:
    """Recognises the two prompt shapes used by the pipeline (generate / judge)."""

    name = "stub-llm"

    def complete(self, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400) -> str:
        user = messages[-1]["content"]
        if "CLAIMS:" in user:
            return self._judge(user)
        return self._generate(user)

    def _judge(self, prompt: str) -> str:
        context = prompt.split("CONTEXT:", 1)[1].split("CLAIMS:", 1)[0]
        claims_block = prompt.split("CLAIMS:", 1)[1]
        verdicts = []
        for line in claims_block.strip().splitlines():
            m = re.match(r"\s*(\d+)[.)]\s*(.+)", line)
            if not m:
                continue
            verdicts.append(f"{m.group(1)}. {'yes' if _overlap(m.group(2), context) >= 0.6 else 'no'}")
        return "\n".join(verdicts)

    def _generate(self, prompt: str) -> str:
        question = prompt.split("QUESTION:", 1)[-1]
        context = prompt.split("CONTEXT:", 1)[-1].split("QUESTION:", 1)[0]
        candidates: list[tuple[float, int, str]] = []
        for block in re.split(r"\n(?=\[\d+\])", context.strip()):
            m = re.match(r"\[(\d+)\]", block)
            if not m:
                continue
            idx = int(m.group(1))
            for line in block.splitlines()[1:]:
                line = line.strip().lstrip("-* ").strip()
                if len(line) < 20:
                    continue
                score = _overlap(question, line)
                candidates.append((score, idx, line))
        candidates.sort(key=lambda c: -c[0])
        picked = [c for c in candidates if c[0] > 0][:2] or candidates[:1]
        if not picked:
            return "I don't have that in Parth's profile."
        return " ".join(f"{line.rstrip('.')} [{idx}]." for _, idx, line in picked)
