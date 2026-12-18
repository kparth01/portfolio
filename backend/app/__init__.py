import os
import sys

# On macOS, faiss-cpu and torch (used by the local sentence-transformers embedder) each bundle their own
# OpenMP runtime; with both loaded, multi-threaded OpenMP crashes the process. The index is tiny, so a
# single OpenMP thread costs nothing. Must run before faiss/torch are imported.
if sys.platform == "darwin":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
