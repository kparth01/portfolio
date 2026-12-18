"""Builds the FAISS index from resume.md. Idempotent: always rebuilds from scratch."""
from __future__ import annotations

import logging

from ..config import Settings
from ..providers.base import Embedder
from .chunking import chunk_resume
from .vectorstore import VectorStore

log = logging.getLogger(__name__)


def build_index(settings: Settings, embedder: Embedder) -> VectorStore:
    markdown = settings.resume_md.read_text(encoding="utf-8")
    chunks = chunk_resume(markdown, settings.chunk_max_tokens, settings.chunk_overlap_bullets)
    vectors = embedder.embed([c.text for c in chunks])
    store = VectorStore.build(vectors, [c.to_dict() for c in chunks], embedder.name)
    store.save(settings.vectorstore_dir)
    log.info("Indexed %d chunks with %s into %s", len(chunks), embedder.name, settings.vectorstore_dir)
    return store


def load_or_build(settings: Settings, embedder: Embedder) -> VectorStore:
    """Load the index; rebuild if missing, stale, or built with a different embedder."""
    d = settings.vectorstore_dir
    if VectorStore.exists(d) and VectorStore.stored_embedder(d) == embedder.name:
        if (d / "index.faiss").stat().st_mtime >= settings.resume_md.stat().st_mtime:
            return VectorStore.load(d)
        log.info("resume.md changed since last ingestion: rebuilding index")
    else:
        log.info("Vector index missing or built with another embedder: building")
    return build_index(settings, embedder)
