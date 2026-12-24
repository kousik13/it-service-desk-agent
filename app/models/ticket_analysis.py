"""TicketAnalysis ORM model."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from app.extensions import db


class TicketAnalysis(db.Model):
    __tablename__ = "ticket_analysis"

    analysis_id = db.Column(db.String(40), primary_key=True)
    ticket_id = db.Column(
        db.String(32),
        db.ForeignKey("tickets.ticket_id"),
        nullable=False,
        index=True,
    )
    extracted_symptoms = db.Column(db.Text, nullable=False, default="[]")
    platform = db.Column(db.String(80), nullable=True)
    application_name = db.Column(db.String(120), nullable=True)
    error_text = db.Column(db.Text, nullable=True)
    business_impact = db.Column(db.Text, nullable=True)
    missing_information = db.Column(db.Text, nullable=False, default="[]")
    classification_confidence = db.Column(db.Float, nullable=False, default=0.0)
    analyzed_at = db.Column(
        db.String(40),
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    )

    ticket = db.relationship("Ticket", back_populates="analyses")

    @property
    def symptoms_list(self) -> list[str]:
        try:
            return json.loads(self.extracted_symptoms or "[]")
        except Exception:
            return []

    @property
    def missing_info_list(self) -> list[str]:
        try:
            return json.loads(self.missing_information or "[]")
        except Exception:
            return []

    def to_dict(self) -> dict:
        return {
            "analysis_id": self.analysis_id,
            "ticket_id": self.ticket_id,
            "extracted_symptoms": self.symptoms_list,
            "platform": self.platform,
            "application_name": self.application_name,
            "error_text": self.error_text,
            "business_impact": self.business_impact,
            "missing_information": self.missing_info_list,
            "classification_confidence": self.classification_confidence,
            "analyzed_at": self.analyzed_at,
        }
