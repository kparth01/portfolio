"""Query embedding + FAISS top-k + similarity threshold."""
from __future__ import annotations

from dataclasses import dataclass

from ..providers.base import Embedder, embed_query
from .vectorstore import SearchHit, VectorStore


@dataclass
class Retriever:
    store: VectorStore
    embedder: Embedder
    top_k: int = 5
    threshold: float = 0.30

    def retrieve(self, query: str) -> list[SearchHit]:
        vec = embed_query(self.embedder, query)
        hits = self.store.search(vec, self.top_k)
        return filter_by_threshold(hits, self.threshold)


def filter_by_threshold(hits: list[SearchHit], threshold: float) -> list[SearchHit]:
    return [h for h in hits if h.score >= threshold]
