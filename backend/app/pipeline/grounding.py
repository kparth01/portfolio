"""Step 4: grounding / hallucination check.

The answer is split into claims (sentences). Each claim is scored two ways:
  * embedding cosine similarity against the retrieved chunks (max over chunks)
  * an LLM judge: "is this claim supported by the context? yes/no" (one batched call)
A claim is kept only if the judge says yes AND similarity >= min_similarity.
Unsupported claims are removed; if the supported ratio falls below min_supported_ratio
(or nothing survives) the safe "not in profile" reply is returned.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

import numpy as np

from ..providers.base import LLM, Embedder, ProviderError, l2_normalize
from ..rag.vectorstore import SearchHit
from .generate import MODEL_NOT_IN_PROFILE, NOT_IN_PROFILE

log = logging.getLogger(__name__)

_CITATION = re.compile(r"\s*\[\d+(?:\s*,\s*\d+)*\]")
_ABBREVIATIONS = {"sr", "jr", "pte", "dr", "mr", "ms", "mrs", "inc", "co", "st", "no", "e.g", "i.e", "vs", "approx"}

JUDGE_SYSTEM = (
    "You are a strict fact-checker. For each numbered claim decide whether it is fully supported by the "
    "CONTEXT. Answer one line per claim in the form '<n>. yes' or '<n>. no'. No other text."
)


@dataclass
class ClaimVerdict:
    text: str
    similarity: float
    judge_supported: bool
    supported: bool


@dataclass
class GroundingResult:
    answer: str
    grounded: bool
    claims: list[ClaimVerdict] = field(default_factory=list)
    fallback: bool = False


def split_claims(answer: str) -> list[str]:
    """Split into sentence-level claims, keeping each sentence's trailing citation."""
    answer = answer.strip()
    if not answer:
        return []
    parts: list[str] = []
    start = 0
    for m in re.finditer(r"[.!?](\s*\[\d+(?:\s*,\s*\d+)*\])?(?=\s+[A-Z0-9\"'(]|\s*$)", answer):
        prev_word = re.search(r"(\w+)$", answer[start : m.start()])
        if not m.group(1) and prev_word and prev_word.group(1).lower() in _ABBREVIATIONS:
            continue
        parts.append(answer[start : m.end()].strip())
        start = m.end()
    if start < len(answer) and answer[start:].strip():
        parts.append(answer[start:].strip())
    # bullet-style answers
    out: list[str] = []
    for p in parts:
        out.extend(s.strip().lstrip("-*• ").strip() for s in p.split("\n") if s.strip().lstrip("-*• ").strip())
    return out


def strip_citations(text: str) -> str:
    return _CITATION.sub("", text).strip()


def _parse_judge(output: str, n: int) -> list[bool]:
    verdicts = [False] * n
    for line in output.splitlines():
        m = re.match(r"\s*(\d+)\s*[.):\-]\s*(yes|no)\b", line.strip(), re.IGNORECASE)
        if m:
            i = int(m.group(1)) - 1
            if 0 <= i < n:
                verdicts[i] = m.group(2).lower() == "yes"
    return verdicts


def judge_claims(llm: LLM, claims: list[str], context: str) -> list[bool]:
    numbered = "\n".join(f"{i}. {c}" for i, c in enumerate(claims, start=1))
    messages = [
        {"role": "system", "content": JUDGE_SYSTEM},
        {"role": "user", "content": f"CONTEXT:\n{context}\n\nCLAIMS:\n{numbered}"},
    ]
    return _parse_judge(llm.complete(messages, temperature=0.0, max_tokens=10 * len(claims) + 20), len(claims))


def claim_similarities(embedder: Embedder, claims: list[str], hits: list[SearchHit]) -> list[float]:
    vecs = l2_normalize(embedder.embed(claims + [h.chunk["text"] for h in hits]))
    claim_vecs, chunk_vecs = vecs[: len(claims)], vecs[len(claims) :]
    sims = claim_vecs @ chunk_vecs.T
    return [float(x) for x in np.max(sims, axis=1)]


def check_grounding(
    answer: str,
    hits: list[SearchHit],
    llm: LLM,
    embedder: Embedder,
    min_similarity: float = 0.25,
    min_supported_ratio: float = 0.5,
) -> GroundingResult:
    if not answer or answer.strip().rstrip(".") in {NOT_IN_PROFILE.rstrip("."), MODEL_NOT_IN_PROFILE.rstrip(".")} or not hits:
        return GroundingResult(NOT_IN_PROFILE, grounded=False, fallback=True)

    raw_claims = split_claims(answer)
    claims = [strip_citations(c) for c in raw_claims]
    pairs = [(r, c) for r, c in zip(raw_claims, claims) if re.search(r"[A-Za-z]{2}", c)]
    if not pairs:
        return GroundingResult(NOT_IN_PROFILE, grounded=False, fallback=True)
    raw_claims, claims = [p[0] for p in pairs], [p[1] for p in pairs]

    context = "\n\n".join(f"[{i}] {h.chunk['text']}" for i, h in enumerate(hits, start=1))
    try:
        sims = claim_similarities(embedder, claims, hits)
    except ProviderError as e:
        log.warning("grounding similarity failed (%s): treating as unsupported", e)
        sims = [0.0] * len(claims)
    try:
        judged = judge_claims(llm, claims, context)
    except ProviderError as e:
        log.warning("grounding judge failed (%s): treating as unsupported", e)
        judged = [False] * len(claims)

    verdicts = [
        ClaimVerdict(c, s, j, supported=j and s >= min_similarity) for c, s, j in zip(claims, sims, judged)
    ]
    log.info("grounding: %s", "; ".join(
        f"sim={v.similarity:.2f} judge={'yes' if v.judge_supported else 'no'} -> {'keep' if v.supported else 'drop'}"
        for v in verdicts))
    kept = [raw for raw, v in zip(raw_claims, verdicts) if v.supported]
    ratio = len(kept) / len(verdicts)
    for v in verdicts:
        if not v.supported:
            log.info("grounding removed claim (sim=%.2f judge=%s): %s", v.similarity, v.judge_supported, v.text)

    if not kept or ratio < min_supported_ratio:
        return GroundingResult(NOT_IN_PROFILE, grounded=False, claims=verdicts, fallback=True)
    return GroundingResult(" ".join(kept), grounded=True, claims=verdicts)
