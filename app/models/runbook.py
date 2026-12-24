"""Runbook ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from app.extensions import db


class Runbook(db.Model):
    __tablename__ = "runbooks"

    runbook_id = db.Column(db.String(40), primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(64), nullable=False, index=True)
    source_type = db.Column(db.String(40), nullable=False)
    source_url = db.Column(db.String(255), nullable=True)
    approval_status = db.Column(db.String(24), nullable=False, default="APPROVED", index=True)
    created_at = db.Column(
        db.String(40),
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    )

    def to_dict(self) -> dict:
        return {
            "runbook_id": self.runbook_id,
            "title": self.title,
            "category": self.category,
            "source_type": self.source_type,
            "source_url": self.source_url,
            "approval_status": self.approval_status,
            "created_at": self.created_at,
        }
