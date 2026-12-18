import numpy as np

from app.config import get_settings
from app.providers.stub import StubEmbedder
from app.rag.ingest import build_index
from app.rag.retrieval import Retriever, filter_by_threshold
from app.rag.vectorstore import VectorStore
from tests.conftest import hit

CHUNKS = [
    {"id": "a", "text": "Accenture Whisper GPT pipeline"},
    {"id": "b", "text": "Spring Java bank"},
    {"id": "c", "text": "Python savings"},
]


def _store(keyword_embedder):
    return VectorStore.build(keyword_embedder.embed([c["text"] for c in CHUNKS]), CHUNKS, keyword_embedder.name)


def test_index_uses_cosine_on_normalised_vectors(keyword_embedder):
    store = _store(keyword_embedder)
    # identical direction, different magnitude -> cosine 1.0
    hits = store.search(np.array([[3, 3, 3, 0, 0, 0, 0, 0, 0, 0]], dtype=np.float32), k=3)
    assert hits[0].chunk["id"] == "a"
    assert abs(hits[0].score - 1.0) < 1e-5
    assert all(-1.0001 <= h.score <= 1.0001 for h in hits)


def test_threshold_drops_low_similarity_chunks(keyword_embedder):
    r = Retriever(_store(keyword_embedder), keyword_embedder, top_k=5, threshold=0.30)
    ids = [h.chunk["id"] for h in r.retrieve("whisper at accenture")]
    assert ids == ["a"]


def test_nothing_passes_for_unrelated_query(keyword_embedder):
    r = Retriever(_store(keyword_embedder), keyword_embedder, top_k=5, threshold=0.30)
    assert r.retrieve("google cooking") == []


def test_filter_by_threshold_boundary():
    hits = [hit("x", 0.31), hit("y", 0.30), hit("z", 0.29)]
    assert [h.score for h in filter_by_threshold(hits, 0.30)] == [0.31, 0.30]


def test_top_k_limit(keyword_embedder):
    r = Retriever(_store(keyword_embedder), keyword_embedder, top_k=2, threshold=-1.0)
    assert len(r.retrieve("java")) == 2


def test_ingestion_is_idempotent(tmp_path):
    s = get_settings().model_copy(update={"data_dir": tmp_path})
    (tmp_path / "resume.md").write_text(get_settings().resume_md.read_text(encoding="utf-8"), encoding="utf-8")
    first = build_index(s, StubEmbedder())
    second = build_index(s, StubEmbedder())
    assert first.index.ntotal == second.index.ntotal > 0
    loaded = VectorStore.load(s.vectorstore_dir)
    assert loaded.chunks == second.chunks
    assert loaded.embedder_name == "stub-hash-4096"
