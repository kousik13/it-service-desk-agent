"""Approved runbook and documentation retrieval using FAISS metadata filtering."""

from __future__ import annotations

from pathlib import Path
from typing import Optional
from langchain_community.vectorstores import FAISS

from app.retrieval.vector_store import load_or_build_faiss_index


class RunbookRetriever:
    """Retrieves only APPROVED runbook and public documentation chunks."""

    def __init__(
        self,
        vectorstore: Optional[FAISS] = None,
        runbooks_dir: Path | str | None = None,
        public_docs_dir: Path | str | None = None,
        index_path: Path | str | None = None,
    ):
        self.vectorstore = vectorstore or load_or_build_faiss_index(
            runbooks_dir=runbooks_dir,
            public_docs_dir=public_docs_dir,
            index_path=index_path,
        )

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        top_k: int = 4,
    ) -> list[dict]:
        """Search FAISS enforcing approval_status == 'APPROVED' and optional category filter."""
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            return []

        metadata_filter: dict[str, str] = {"approval_status": "APPROVED"}
        if category and category in {"VPN_CONNECTIVITY", "EMAIL_SETUP", "SOFTWARE_ACCESS"}:
            metadata_filter["category"] = category

        total_vectors = getattr(self.vectorstore.index, "ntotal", 100) or 100
        results = self.vectorstore.similarity_search_with_score(
            cleaned_query,
            k=top_k,
            filter=metadata_filter,
            fetch_k=max(100, int(total_vectors)),
        )

        hits: list[dict] = []
        seen_sections: set[str] = set()
        for doc, distance in results:
            meta = doc.metadata or {}
            if meta.get("approval_status") != "APPROVED":
                continue
            if category and meta.get("category") != category:
                continue

            section_id = str(meta.get("section_id", ""))
            if section_id in seen_sections:
                continue
            seen_sections.add(section_id)

            # Convert L2 distance into a bounded 0..1 relevance score for UI readability.
            relevance = round(1.0 / (1.0 + max(0.0, float(distance))), 4)
            hits.append(
                {
                    "document_id": meta.get("document_id", ""),
                    "title": meta.get("title", ""),
                    "category": meta.get("category", ""),
                    "section_id": section_id,
                    "instructions": doc.page_content.strip(),
                    "source_document": meta.get("source_document", ""),
                    "source_type": meta.get("source_type", ""),
                    "source_url": meta.get("source_url", ""),
                    "approval_status": meta.get("approval_status", ""),
                    "relevance_score": relevance,
                }
            )
        return hits
