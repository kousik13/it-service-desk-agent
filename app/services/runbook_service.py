"""Service wrapper for approved runbooks metadata and retrieval."""

from __future__ import annotations

from typing import Optional

from app.models.runbook import Runbook
from app.tools.search_runbooks import search_runbooks


class RunbookService:
    def list_runbooks(self, approved_only: bool = True) -> list[Runbook]:
        query = Runbook.query
        if approved_only:
            query = query.filter(Runbook.approval_status == "APPROVED")
        return query.order_by(Runbook.category.asc(), Runbook.runbook_id.asc()).all()

    def search_approved(self, query: str, category: Optional[str] = None, top_k: int = 4) -> list[dict]:
        return search_runbooks(query=query, category=category, top_k=top_k)
