"""Query embedding + FAISS top-k + similarity threshold, with current-role routing."""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..providers.base import Embedder, embed_query
from .vectorstore import SearchHit, VectorStore

# "What is he currently working on?", "what's his current role", "where does he work now", "what's he doing these days"
_NOW = r"(current(ly)?|now|nowadays|these days|at (the )?moment|present(ly)?|right now|today|latest)"
_WORK = r"(work\w*|role|job|position|title|doing|do|employ\w*|company|employer|focus\w*|building|busy|up to)"
_CURRENT_INTENT = re.compile(rf"\b{_NOW}\b.*\b{_WORK}\b|\b{_WORK}\b.*\b{_NOW}\b", re.IGNORECASE)
_CURRENT_EXPANSION = " (his current role and present job: what he is currently working on now)"


def is_current_role_question(query: str) -> bool:
    return bool(_CURRENT_INTENT.search(query))


@dataclass
class Retriever:
    store: VectorStore
    embedder: Embedder
    top_k: int = 5
    threshold: float = 0.30

    def retrieve(self, query: str) -> list[SearchHit]:
        current = is_current_role_question(query)
        vec = embed_query(self.embedder, query + _CURRENT_EXPANSION if current else query)
        hits = filter_by_threshold(self.store.search(vec, self.top_k), self.threshold)
        if current:
            # always give a "what is he doing now" question the current-role chunk(s), first, whatever the embedder scored
            have = {h.chunk.get("id") for h in hits}
            pinned = [SearchHit(c, max(self.threshold, 0.0)) for c in self.store.chunks
                      if (c.get("extra") or {}).get("current") and c.get("id") not in have]
            hits = (pinned + hits)[: max(self.top_k, len(pinned))]
        return hits


def filter_by_threshold(hits: list[SearchHit], threshold: float) -> list[SearchHit]:
    return [h for h in hits if h.score >= threshold]
