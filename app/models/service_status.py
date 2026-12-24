"""ServiceStatus ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from app.extensions import db

ALLOWED_SERVICE_STATUSES = ("OPERATIONAL", "DEGRADED", "OUTAGE", "UNKNOWN")


class ServiceStatus(db.Model):
    __tablename__ = "service_status"

    service_id = db.Column(db.String(32), primary_key=True)
    service_name = db.Column(db.String(64), nullable=False, unique=True, index=True)
    status = db.Column(db.String(24), nullable=False, default="UNKNOWN")
    affected_users = db.Column(db.Integer, nullable=False, default=0)
    incident_id = db.Column(db.String(40), nullable=True)
    status_message = db.Column(db.Text, nullable=True)
    last_updated = db.Column(
        db.String(40),
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    )

    def to_dict(self) -> dict:
        return {
            "service_id": self.service_id,
            "service_name": self.service_name,
            "status": self.status,
            "affected_users": self.affected_users,
            "incident_id": self.incident_id,
            "status_message": self.status_message,
            "last_updated": self.last_updated,
        }
