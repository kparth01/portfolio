"""FAISS IndexFlatIP over L2-normalised vectors (inner product == cosine similarity)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np

from ..providers.base import l2_normalize

INDEX_FILE = "index.faiss"
META_FILE = "chunks.json"


@dataclass
class SearchHit:
    chunk: dict
    score: float


class VectorStore:
    def __init__(self, index: faiss.Index, chunks: list[dict], embedder_name: str):
        self.index = index
        self.chunks = chunks
        self.embedder_name = embedder_name

    @classmethod
    def build(cls, vectors: np.ndarray, chunks: list[dict], embedder_name: str) -> "VectorStore":
        vecs = l2_normalize(vectors)
        index = faiss.IndexFlatIP(vecs.shape[1])
        index.add(vecs)
        return cls(index, chunks, embedder_name)

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(directory / INDEX_FILE))
        meta = {"embedder": self.embedder_name, "dim": self.index.d, "chunks": self.chunks}
        (directory / META_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> "VectorStore":
        index = faiss.read_index(str(directory / INDEX_FILE))
        meta = json.loads((directory / META_FILE).read_text(encoding="utf-8"))
        return cls(index, meta["chunks"], meta["embedder"])

    @staticmethod
    def exists(directory: Path) -> bool:
        return (directory / INDEX_FILE).exists() and (directory / META_FILE).exists()

    @staticmethod
    def stored_embedder(directory: Path) -> str | None:
        try:
            return json.loads((directory / META_FILE).read_text(encoding="utf-8")).get("embedder")
        except (OSError, ValueError):
            return None

    def search(self, query_vector: np.ndarray, k: int) -> list[SearchHit]:
        q = l2_normalize(query_vector)
        k = min(k, self.index.ntotal)
        if k == 0:
            return []
        scores, ids = self.index.search(q, k)
        return [SearchHit(self.chunks[i], float(s)) for s, i in zip(scores[0], ids[0]) if i >= 0]
