"""Ticket inbox, creation, detail view, and full AI triage execution routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.extensions import db
from app.models.employee import Employee
from app.models.runbook import Runbook
from app.models.ticket import Ticket
from app.services.response_generation_service import ResponseGenerationService
from app.services.review_service import ReviewService
from app.services.ticket_analysis_service import TicketAnalysisService, TicketExtractionResult
from app.services.tool_calling_service import ToolCallingService
from app.services.triage_engine import route_ticket

tickets_bp = Blueprint("tickets", __name__)


@tickets_bp.route("/tickets", methods=["GET"])
@login_required
def list_tickets():
    category_filter = (request.args.get("category") or "ALL").strip()
    priority_filter = (request.args.get("priority") or "ALL").strip()
    status_filter = (request.args.get("status") or "ALL").strip()
    queue_filter = (request.args.get("queue") or "ALL").strip()

    query = Ticket.query
    if category_filter != "ALL":
        query = query.filter(Ticket.category == category_filter)
    if priority_filter != "ALL":
        query = query.filter(Ticket.priority == priority_filter)
    if status_filter != "ALL":
        query = query.filter(Ticket.status == status_filter)

    tickets = query.order_by(Ticket.created_at.desc()).all()
    if queue_filter != "ALL":
        tickets = [
            t for t in tickets
            if t.latest_review and t.latest_review.recommended_queue == queue_filter
        ]

    employees = Employee.query.order_by(Employee.employee_name.asc()).all()
    return render_template(
        "tickets.html",
        tickets=tickets,
        employees=employees,
        category_filter=category_filter,
        priority_filter=priority_filter,
        status_filter=status_filter,
        queue_filter=queue_filter,
    )


@tickets_bp.route("/tickets/create", methods=["POST"])
@login_required
def create_ticket():
    employee_id = (request.form.get("employee_id") or "").strip()
    subject = (request.form.get("subject") or "").strip()
    description = (request.form.get("description") or "").strip()
    priority = (request.form.get("priority") or "MEDIUM").strip().upper()

    if not employee_id or not subject or not description:
        flash("Employee, subject, and description are required to create a ticket.", "danger")
        return redirect(url_for("tickets.list_tickets"))

    if not db.session.get(Employee, employee_id):
        flash("Selected employee does not exist.", "danger")
        return redirect(url_for("tickets.list_tickets"))

    if priority not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        priority = "MEDIUM"

    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    ticket = Ticket(
        ticket_id=f"TKT-{uuid.uuid4().hex[:6].upper()}",
        employee_id=employee_id,
        subject=subject,
        description=description,
        category=None,
        priority=priority,
        status="NEW",
        created_at=now_iso,
        updated_at=now_iso,
    )
    db.session.add(ticket)
    db.session.commit()
    flash(f"Ticket {ticket.ticket_id} created.", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket.ticket_id))


@tickets_bp.route("/tickets/<ticket_id>", methods=["GET"])
@login_required
def ticket_detail(ticket_id: str):
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        flash(f"Ticket {ticket_id} not found.", "danger")
        return redirect(url_for("tickets.list_tickets"))

    latest_analysis = ticket.latest_analysis
    latest_review = ticket.latest_review
    tool_results = ticket.tool_results

    # Pull latest tool outputs cleanly for structured rendering
    latest_tools_by_name = {}
    for tr in tool_results:
        latest_tools_by_name[tr.tool_name] = tr.to_dict()

    service_status = (latest_tools_by_name.get("get_service_status") or {}).get("output_data")
    runbook_hits = (latest_tools_by_name.get("search_runbooks") or {}).get("output_data") or []
    related_tickets = (latest_tools_by_name.get("find_related_tickets") or {}).get("output_data") or []
    approved_runbooks = Runbook.query.filter_by(approval_status="APPROVED").all()

    return render_template(
        "ticket_detail.html",
        ticket=ticket,
        analysis=latest_analysis,
        review=latest_review,
        tool_results=[tr.to_dict() for tr in tool_results],
        service_status=service_status,
        runbook_hits=runbook_hits if isinstance(runbook_hits, list) else [],
        related_tickets=related_tickets if isinstance(related_tickets, list) else [],
        approved_runbooks=approved_runbooks,
    )


@tickets_bp.route("/tickets/<ticket_id>/analyze", methods=["POST"])
@login_required
def analyze_ticket(ticket_id: str):
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        flash(f"Ticket {ticket_id} not found.", "danger")
        return redirect(url_for("tickets.list_tickets"))

    ticket.status = "ANALYZING"
    db.session.commit()

    analysis_svc = TicketAnalysisService()
    tool_svc = ToolCallingService()
    response_svc = ResponseGenerationService()
    review_svc = ReviewService()

    extraction: TicketExtractionResult = analysis_svc.extract_ticket_info(
        subject=ticket.subject,
        description=ticket.description,
        allow_offline_fallback=True,
    )
    analysis_svc.save_analysis(ticket.ticket_id, extraction)

    tool_bundle = tool_svc.run_tools_for_ticket(
        ticket_id=ticket.ticket_id,
        subject=ticket.subject,
        description=ticket.description,
        extraction=extraction,
        persist_logs=True,
    )

    triage = route_ticket(
        extraction=extraction,
        service_status=tool_bundle["service_status"],
        runbook_hits=tool_bundle["runbook_hits"],
        ticket_priority=ticket.priority,
    )

    generated = response_svc.generate_response(
        ticket_id=ticket.ticket_id,
        employee_name=ticket.employee.employee_name if ticket.employee else "Employee",
        subject=ticket.subject,
        description=ticket.description,
        extraction=extraction,
        service_status=tool_bundle["service_status"],
        runbook_hits=tool_bundle["runbook_hits"],
        triage=triage,
        allow_offline_fallback=True,
    )

    review_svc.create_initial_review_draft(ticket, triage, generated)

    if extraction.is_offline_extraction or generated.is_offline_template:
        flash(
            "Triage completed in offline safeguard mode (check GROQ_API_KEY configuration).",
            "warning",
        )
    else:
        flash(
            f"AI triage complete: {triage.category} -> {triage.action} ({triage.recommended_queue}).",
            "success",
        )

    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket.ticket_id))
