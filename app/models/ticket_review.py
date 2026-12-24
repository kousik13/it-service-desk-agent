"""TicketReview ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from app.extensions import db


class TicketReview(db.Model):
    __tablename__ = "ticket_reviews"

    review_id = db.Column(db.String(40), primary_key=True)
    ticket_id = db.Column(
        db.String(32),
        db.ForeignKey("tickets.ticket_id"),
        nullable=False,
        index=True,
    )
    ai_category = db.Column(db.String(64), nullable=False)
    ai_recommendation = db.Column(db.String(40), nullable=False)
    recommended_queue = db.Column(db.String(64), nullable=False)
    reviewer_decision = db.Column(db.String(40), nullable=True)
    reviewer_name = db.Column(db.String(120), nullable=True)
    reviewer_notes = db.Column(db.Text, nullable=True)
    original_draft = db.Column(db.Text, nullable=True)
    edited_draft = db.Column(db.Text, nullable=True)
    review_status = db.Column(db.String(32), nullable=False, default="AWAITING_REVIEW", index=True)
    reviewed_at = db.Column(
        db.String(40),
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    )

    ticket = db.relationship("Ticket", back_populates="reviews")

    def to_dict(self) -> dict:
        return {
            "review_id": self.review_id,
            "ticket_id": self.ticket_id,
            "ai_category": self.ai_category,
            "ai_recommendation": self.ai_recommendation,
            "recommended_queue": self.recommended_queue,
            "reviewer_decision": self.reviewer_decision,
            "reviewer_name": self.reviewer_name,
            "reviewer_notes": self.reviewer_notes,
            "original_draft": self.original_draft,
            "edited_draft": self.edited_draft,
            "review_status": self.review_status,
            "reviewed_at": self.reviewed_at,
        }
