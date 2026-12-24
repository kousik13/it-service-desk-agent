"""Read-only Tool A: Search approved IT runbooks and public docs via FAISS."""

from __future__ import annotations

from typing import Optional

from app.retrieval.retriever import RunbookRetriever

_SHARED_RETRIEVER: Optional[RunbookRetriever] = None


def set_shared_retriever(retriever: RunbookRetriever) -> None:
    global _SHARED_RETRIEVER
    _SHARED_RETRIEVER = retriever


def search_runbooks(
    query: str,
    category: Optional[str] = None,
    top_k: int = 4,
    retriever: Optional[RunbookRetriever] = None,
) -> list[dict]:
    """Read-only search over APPROVED runbooks and trusted documentation."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("search_runbooks query must be a non-empty string.")
    if len(query) > 600:
        query = query[:600]

    active_retriever = retriever or _SHARED_RETRIEVER
    if active_retriever is None:
        active_retriever = RunbookRetriever()
        set_shared_retriever(active_retriever)

    return active_retriever.search(query=query.strip(), category=category, top_k=top_k)
