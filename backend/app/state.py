"""Process-wide service container built at startup."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from .config import Settings
from .pipeline.chat import ChatPipeline
from .pipeline.history import HistoryStore
from .providers.factory import FallbackVoice, get_embedder, get_llm, get_voice
from .rag.ingest import load_or_build
from .rag.retrieval import Retriever
from .rag.vectorstore import VectorStore

log = logging.getLogger(__name__)


@dataclass
class Services:
    settings: Settings
    store: VectorStore
    pipeline: ChatPipeline
    voice: FallbackVoice
    llm_name: str
    embedder_name: str


def build_services(settings: Settings) -> Services:
    embedder = get_embedder(settings)
    llm = get_llm(settings)
    store = load_or_build(settings, embedder)
    is_stub = embedder.name.startswith("stub")
    threshold = settings.stub_similarity_threshold if is_stub else settings.similarity_threshold
    claim_min_sim = settings.stub_similarity_threshold if is_stub else settings.grounding_claim_min_similarity
    retriever = Retriever(store, embedder, settings.top_k, threshold)
    pipeline = ChatPipeline(
        retriever, llm, embedder, HistoryStore(settings.history_turns),
        claim_min_sim, settings.grounding_min_supported_ratio, settings.max_input_chars,
    )
    log.info("Services ready: llm=%s embedder=%s chunks=%d", llm.name, embedder.name, store.index.ntotal)
    return Services(settings, store, pipeline, get_voice(settings), llm.name, embedder.name)
