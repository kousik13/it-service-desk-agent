"""Employee ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from app.extensions import db


class Employee(db.Model):
    __tablename__ = "employees"

    employee_id = db.Column(db.String(32), primary_key=True)
    employee_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), nullable=False, unique=True)
    department = db.Column(db.String(80), nullable=False)
    created_at = db.Column(
        db.String(40),
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    )

    tickets = db.relationship("Ticket", back_populates="employee", lazy="select")

    def to_dict(self) -> dict:
        return {
            "employee_id": self.employee_id,
            "employee_name": self.employee_name,
            "email": self.email,
            "department": self.department,
            "created_at": self.created_at,
        }
