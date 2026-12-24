"""Ticket ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from app.extensions import db


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Ticket(db.Model):
    __tablename__ = "tickets"

    ticket_id = db.Column(db.String(32), primary_key=True)
    employee_id = db.Column(
        db.String(32),
        db.ForeignKey("employees.employee_id"),
        nullable=False,
        index=True,
    )
    subject = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(64), nullable=True, index=True)
    priority = db.Column(db.String(24), nullable=False, default="MEDIUM", index=True)
    status = db.Column(db.String(32), nullable=False, default="NEW", index=True)
    created_at = db.Column(db.String(40), nullable=False, default=_now_iso)
    updated_at = db.Column(db.String(40), nullable=False, default=_now_iso, onupdate=_now_iso)

    employee = db.relationship("Employee", back_populates="tickets")
    analyses = db.relationship(
        "TicketAnalysis",
        back_populates="ticket",
        order_by="TicketAnalysis.analyzed_at.desc()",
        cascade="all, delete-orphan",
    )
    tool_results = db.relationship(
        "ToolResult",
        back_populates="ticket",
        order_by="ToolResult.executed_at.asc()",
        cascade="all, delete-orphan",
    )
    reviews = db.relationship(
        "TicketReview",
        back_populates="ticket",
        order_by="TicketReview.reviewed_at.desc()",
        cascade="all, delete-orphan",
    )

    @property
    def latest_analysis(self):
        return self.analyses[0] if self.analyses else None

    @property
    def latest_review(self):
        return self.reviews[0] if self.reviews else None

    def to_dict(self) -> dict:
        latest_rev = self.latest_review
        return {
            "ticket_id": self.ticket_id,
            "employee_id": self.employee_id,
            "employee_name": self.employee.employee_name if self.employee else None,
            "department": self.employee.department if self.employee else None,
            "subject": self.subject,
            "description": self.description,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "recommended_queue": latest_rev.recommended_queue if latest_rev else None,
            "ai_recommendation": latest_rev.ai_recommendation if latest_rev else None,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
