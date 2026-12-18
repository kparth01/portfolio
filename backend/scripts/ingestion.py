"""Chunk + embed data/resume.md into data/vectorstore/{index.faiss,chunks.json}.

Usage (from repo root):  python backend/scripts/ingestion.py
Uses the configured embedding provider; falls back to the offline stub embedder when no API
key is set (pass --stub to force it). Re-running always rebuilds the index.
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.providers.factory import get_embedder  # noqa: E402
from app.providers.stub import StubEmbedder  # noqa: E402
from app.rag.ingest import build_index  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stub", action="store_true", help="force the offline stub embedder")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    settings = get_settings()
    embedder = StubEmbedder() if args.stub else get_embedder(settings)
    store = build_index(settings, embedder)
    print(f"OK: {store.index.ntotal} chunks, dim={store.index.d}, embedder={store.embedder_name}")
    for c in store.chunks:
        print(f"  {c['id']}  {c['tokens']:>4} tok  {c['section']:<16} {c['role'] or ''}")


if __name__ == "__main__":
    main()
