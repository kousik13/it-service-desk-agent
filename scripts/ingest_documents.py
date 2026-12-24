"""Ingest approved internal runbooks and curated public docs into FAISS."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.retrieval.vector_store import build_and_persist_faiss_index


def main() -> None:
    vector_store = build_and_persist_faiss_index()
    total_vectors = vector_store.index.ntotal if vector_store else 0
    print(f"FAISS index built and saved successfully ({total_vectors} chunks).")


if __name__ == "__main__":
    main()
