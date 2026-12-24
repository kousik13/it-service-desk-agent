"""Controlled tool-calling orchestrator that validates inputs and logs append-only ToolResult rows."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from app.extensions import db
from app.models.tool_result import ToolResult
from app.services.ticket_analysis_service import TicketExtractionResult
from app.tools.find_related_tickets import find_related_tickets
from app.tools.get_service_status import get_service_status
from app.tools.search_runbooks import search_runbooks

CATEGORY_TO_SERVICE = {
    "VPN_CONNECTIVITY": "VPN",
    "EMAIL_SETUP": "Email",
    "SOFTWARE_ACCESS": "Software Access",
}


class ToolCallingService:
    """Executes controlled read-only tools and preserves immutable audit logs in tool_results."""

    def _record_tool_result(
        self,
        ticket_id: str,
        tool_name: str,
        input_params: dict,
        output_data: object,
        execution_status: str = "SUCCESS",
    ) -> ToolResult:
        row = ToolResult(
            tool_result_id=f"TOOL-{uuid.uuid4().hex[:10].upper()}",
            ticket_id=ticket_id,
            tool_name=tool_name,
            input_parameters=json.dumps(input_params, ensure_ascii=False),
            output_data=json.dumps(output_data, ensure_ascii=False),
            execution_status=execution_status,
            executed_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        )
        db.session.add(row)
        db.session.commit()
        return row

    def run_tools_for_ticket(
        self,
        ticket_id: str,
        subject: str,
        description: str,
        extraction: TicketExtractionResult,
        status_override: Optional[dict] = None,
        persist_logs: bool = True,
    ) -> dict:
        """Execute search_runbooks, get_service_status, and find_related_tickets."""
        service_name = CATEGORY_TO_SERVICE.get(extraction.category)

        # 1. Service Status Tool
        if service_name:
            svc_params = {"service": service_name}
            try:
                service_status = get_service_status(service_name, fixture_override=status_override)
                svc_exec = "SUCCESS"
            except Exception as exc:
                service_status = {
                    "service": service_name,
                    "status": "UNKNOWN",
                    "affected_users": 0,
                    "incident_id": None,
                    "message": f"Tool error: {exc}",
                }
                svc_exec = "ERROR"
        else:
            svc_params = {"service": "UNSUPPORTED"}
            service_status = {
                "service": "UNKNOWN",
                "status": "UNKNOWN",
                "affected_users": 0,
                "incident_id": None,
                "message": "Category unsupported or ambiguous; no service mapped.",
            }
            svc_exec = "SKIPPED"

        if persist_logs:
            self._record_tool_result(ticket_id, "get_service_status", svc_params, service_status, svc_exec)

        # 2. Runbook Search Tool
        if extraction.category in CATEGORY_TO_SERVICE:
            query_parts = [
                subject,
                extraction.platform or "",
                extraction.application_name or "",
                extraction.error_text or "",
                " ".join(extraction.symptoms),
            ]
            rb_query = " ".join(p for p in query_parts if p).strip() or description[:200]
            rb_params = {"query": rb_query, "category": extraction.category, "top_k": 4}
            try:
                runbook_hits = search_runbooks(
                    query=rb_query,
                    category=extraction.category,
                    top_k=4,
                )
                rb_exec = "SUCCESS"
            except Exception as exc:
                runbook_hits = []
                rb_exec = f"ERROR: {exc}"[:24]
        else:
            rb_params = {"query": subject, "category": "UNSUPPORTED"}
            runbook_hits = []
            rb_exec = "SKIPPED"

        if persist_logs:
            self._record_tool_result(ticket_id, "search_runbooks", rb_params, runbook_hits, rb_exec)

        # 3. Related Tickets Tool (Read-Only)
        if service_name:
            rel_params = {"service": service_name, "exclude_ticket_id": ticket_id}
            try:
                related_tickets = find_related_tickets(
                    service=service_name,
                    query_text=f"{subject} {description}",
                    exclude_ticket_id=ticket_id,
                    top_k=3,
                )
                rel_exec = "SUCCESS"
            except Exception:
                related_tickets = []
                rel_exec = "ERROR"
        else:
            rel_params = {"service": "UNSUPPORTED"}
            related_tickets = []
            rel_exec = "SKIPPED"

        if persist_logs:
            self._record_tool_result(ticket_id, "find_related_tickets", rel_params, related_tickets, rel_exec)

        return {
            "service_status": service_status,
            "runbook_hits": runbook_hits,
            "related_tickets": related_tickets,
        }
