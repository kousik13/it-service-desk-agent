"""Read-only Tool C: Find related historical tickets by category/service and symptom overlap."""

from __future__ import annotations

import re
from typing import Optional

from app.models.service_status import ServiceStatus
from app.models.ticket import Ticket
from app.tools.get_service_status import normalize_service_name

SERVICE_TO_CATEGORY = {
    "VPN": "VPN_CONNECTIVITY",
    "Email": "EMAIL_SETUP",
    "Software Access": "SOFTWARE_ACCESS",
}


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{3,}", (text or "").lower())}


def find_related_tickets(
    service: str,
    query_text: str = "",
    exclude_ticket_id: Optional[str] = None,
    top_k: int = 3,
) -> list[dict]:
    """Read-only search over existing tickets matching the target service/category."""
    if not isinstance(service, str) or not service.strip():
        return []

    canonical_service = normalize_service_name(service)
    category = SERVICE_TO_CATEGORY.get(canonical_service or "", service.strip().upper())

    query = Ticket.query.filter(Ticket.category == category)
    if exclude_ticket_id:
        query = query.filter(Ticket.ticket_id != exclude_ticket_id)

    candidates = query.order_by(Ticket.created_at.desc()).limit(30).all()
    if not candidates:
        return []

    svc_row = (
        ServiceStatus.query.filter(ServiceStatus.service_name.ilike(canonical_service)).first()
        if canonical_service
        else None
    )
    active_incident = svc_row.incident_id if svc_row and svc_row.incident_id else None

    q_toks = _tokens(query_text)
    scored: list[tuple[float, Ticket]] = []
    for t in candidates:
        t_toks = _tokens(f"{t.subject} {t.description}")
        if q_toks and t_toks:
            jaccard = len(q_toks & t_toks) / max(1, len(q_toks | t_toks))
        else:
            jaccard = 0.2
        scored.append((round(jaccard, 3), t))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [
        {
            "ticket_id": t.ticket_id,
            "subject": t.subject,
            "category": t.category,
            "status": t.status,
            "similarity_score": score,
            "incident_reference": active_incident,
        }
        for score, t in scored[:top_k]
    ]
