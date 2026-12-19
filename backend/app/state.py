"""Process-wide service container built at startup."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from .config import Settings
from .convo_log import ConvoLog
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
    # Cosine scales differ per embedding model, so thresholds are calibrated per embedder family.
    if embedder.name.startswith("stub"):
        threshold = claim_min_sim = settings.stub_similarity_threshold
    elif embedder.name.startswith("local:"):
        threshold, claim_min_sim = settings.local_similarity_threshold, settings.local_claim_min_similarity
    else:
        threshold, claim_min_sim = settings.similarity_threshold, settings.grounding_claim_min_similarity
    retriever = Retriever(store, embedder, settings.top_k, threshold)
    pipeline = ChatPipeline(
        retriever, llm, embedder, HistoryStore(settings.history_turns),
        claim_min_sim, settings.grounding_min_supported_ratio, settings.max_input_chars, settings.agent_max_steps,
        convo_log=ConvoLog(settings.convo_log_path, settings.convo_log_max_bytes),
    )
    log.info("Services ready: llm=%s embedder=%s chunks=%d threshold=%.2f claim_min_sim=%.2f",
             llm.name, embedder.name, store.index.ntotal, threshold, claim_min_sim)
    return Services(settings, store, pipeline, get_voice(settings), llm.name, embedder.name)
