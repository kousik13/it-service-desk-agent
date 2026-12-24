"""Human-in-the-loop review persistence service (approve, edit, escalate, override)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from app.extensions import db
from app.models.ticket import Ticket
from app.models.ticket_review import TicketReview
from app.services.response_generation_service import GeneratedSupportResponse
from app.services.triage_engine import TriageDecision


class ReviewService:
    """Manages ticket review state transitions and immutable audit records."""

    def create_initial_review_draft(
        self,
        ticket: Ticket,
        triage: TriageDecision,
        generated: GeneratedSupportResponse,
    ) -> TicketReview:
        review = TicketReview(
            review_id=f"REV-{uuid.uuid4().hex[:10].upper()}",
            ticket_id=ticket.ticket_id,
            ai_category=triage.category,
            ai_recommendation=triage.action,
            recommended_queue=triage.recommended_queue,
            reviewer_decision=None,
            reviewer_name=None,
            reviewer_notes=generated.handoff_summary or triage.reason,
            original_draft=generated.draft_response,
            edited_draft=generated.draft_response,
            review_status=triage.resulting_ticket_status,
            reviewed_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        )
        ticket.category = triage.category
        ticket.status = triage.resulting_ticket_status
        ticket.updated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        db.session.add(review)
        db.session.commit()
        return review

    def _latest_or_new_context(self, ticket: Ticket) -> tuple[str, str, str, str]:
        latest = ticket.latest_review
        if latest:
            return (
                latest.ai_category,
                latest.ai_recommendation,
                latest.recommended_queue,
                latest.original_draft or "",
            )
        return (
            ticket.category or "UNSUPPORTED",
            "ESCALATE_TO_HUMAN",
            "SERVICE_DESK_REVIEW",
            "",
        )

    def approve_ticket(
        self,
        ticket: Ticket,
        reviewer_name: str,
        edited_draft: Optional[str] = None,
        reviewer_notes: Optional[str] = None,
    ) -> TicketReview:
        ai_cat, ai_rec, rec_queue, orig_draft = self._latest_or_new_context(ticket)
        now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

        new_status = "AWAITING_CLARIFICATION" if ai_rec == "ASK_CLARIFICATION" else "APPROVED"
        if ai_rec == "ESCALATE_TO_HUMAN":
            new_status = "ESCALATED"

        review = TicketReview(
            review_id=f"REV-{uuid.uuid4().hex[:10].upper()}",
            ticket_id=ticket.ticket_id,
            ai_category=ai_cat,
            ai_recommendation=ai_rec,
            recommended_queue=rec_queue,
            reviewer_decision="APPROVED",
            reviewer_name=reviewer_name.strip(),
            reviewer_notes=(reviewer_notes or "").strip() or None,
            original_draft=orig_draft,
            edited_draft=(edited_draft if edited_draft is not None else orig_draft),
            review_status="APPROVED",
            reviewed_at=now_iso,
        )
        ticket.status = new_status
        ticket.updated_at = now_iso
        db.session.add(review)
        db.session.commit()
        return review

    def save_draft_edit(
        self,
        ticket: Ticket,
        reviewer_name: str,
        edited_draft: str,
        reviewer_notes: Optional[str] = None,
    ) -> TicketReview:
        ai_cat, ai_rec, rec_queue, orig_draft = self._latest_or_new_context(ticket)
        now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        review = TicketReview(
            review_id=f"REV-{uuid.uuid4().hex[:10].upper()}",
            ticket_id=ticket.ticket_id,
            ai_category=ai_cat,
            ai_recommendation=ai_rec,
            recommended_queue=rec_queue,
            reviewer_decision="EDITED_DRAFT",
            reviewer_name=reviewer_name.strip(),
            reviewer_notes=(reviewer_notes or "").strip() or None,
            original_draft=orig_draft,
            edited_draft=edited_draft,
            review_status=ticket.status,
            reviewed_at=now_iso,
        )
        ticket.updated_at = now_iso
        db.session.add(review)
        db.session.commit()
        return review

    def escalate_ticket(
        self,
        ticket: Ticket,
        reviewer_name: str,
        reviewer_notes: str,
        edited_draft: Optional[str] = None,
    ) -> TicketReview:
        ai_cat, ai_rec, rec_queue, orig_draft = self._latest_or_new_context(ticket)
        now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        review = TicketReview(
            review_id=f"REV-{uuid.uuid4().hex[:10].upper()}",
            ticket_id=ticket.ticket_id,
            ai_category=ai_cat,
            ai_recommendation=ai_rec,
            recommended_queue=rec_queue,
            reviewer_decision="ESCALATE_TO_HUMAN",
            reviewer_name=reviewer_name.strip(),
            reviewer_notes=(reviewer_notes or "").strip() or "Escalated by support reviewer.",
            original_draft=orig_draft,
            edited_draft=(edited_draft if edited_draft is not None else orig_draft),
            review_status="ESCALATED",
            reviewed_at=now_iso,
        )
        ticket.status = "ESCALATED"
        ticket.updated_at = now_iso
        db.session.add(review)
        db.session.commit()
        return review

    def override_ticket(
        self,
        ticket: Ticket,
        reviewer_name: str,
        override_decision: str,
        override_reason: str,
        edited_draft: Optional[str] = None,
    ) -> TicketReview:
        if not override_reason or not override_reason.strip():
            raise ValueError("Override reason is mandatory when overriding the AI recommendation.")

        ai_cat, ai_rec, rec_queue, orig_draft = self._latest_or_new_context(ticket)
        cleaned_decision = override_decision.strip().upper()
        if cleaned_decision == ai_rec:
            raise ValueError("Override decision must differ from the original AI recommendation.")

        now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        status_map = {
            "SUGGEST_NEXT_STEP": "APPROVED",
            "ASK_CLARIFICATION": "AWAITING_CLARIFICATION",
            "ESCALATE_TO_HUMAN": "ESCALATED",
            "CLOSED": "CLOSED",
        }
        new_ticket_status = status_map.get(cleaned_decision, "APPROVED")

        review = TicketReview(
            review_id=f"REV-{uuid.uuid4().hex[:10].upper()}",
            ticket_id=ticket.ticket_id,
            ai_category=ai_cat,
            ai_recommendation=ai_rec,
            recommended_queue=rec_queue,
            reviewer_decision=cleaned_decision,
            reviewer_name=reviewer_name.strip(),
            reviewer_notes=override_reason.strip(),
            original_draft=orig_draft,
            edited_draft=(edited_draft if edited_draft is not None else orig_draft),
            review_status="OVERRIDDEN",
            reviewed_at=now_iso,
        )
        ticket.status = new_ticket_status
        ticket.updated_at = now_iso
        db.session.add(review)
        db.session.commit()
        return review
