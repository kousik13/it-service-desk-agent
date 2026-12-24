"""ToolResult ORM model (append-only audit log of read-only tool executions)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from app.extensions import db


class ToolResult(db.Model):
    __tablename__ = "tool_results"

    tool_result_id = db.Column(db.String(40), primary_key=True)
    ticket_id = db.Column(
        db.String(32),
        db.ForeignKey("tickets.ticket_id"),
        nullable=False,
        index=True,
    )
    tool_name = db.Column(db.String(80), nullable=False, index=True)
    input_parameters = db.Column(db.Text, nullable=False)
    output_data = db.Column(db.Text, nullable=False)
    execution_status = db.Column(db.String(24), nullable=False, default="SUCCESS")
    executed_at = db.Column(
        db.String(40),
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    )

    ticket = db.relationship("Ticket", back_populates="tool_results")

    def to_dict(self) -> dict:
        try:
            parsed_in = json.loads(self.input_parameters)
        except Exception:
            parsed_in = self.input_parameters
        try:
            parsed_out = json.loads(self.output_data)
        except Exception:
            parsed_out = self.output_data
        return {
            "tool_result_id": self.tool_result_id,
            "ticket_id": self.ticket_id,
            "tool_name": self.tool_name,
            "input_parameters": parsed_in,
            "output_data": parsed_out,
            "execution_status": self.execution_status,
            "executed_at": self.executed_at,
        }
