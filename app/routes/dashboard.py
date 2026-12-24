"""Dashboard, Review History, and Service Health routes."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.models.ticket import Ticket
from app.models.ticket_review import TicketReview
from app.services.service_status_service import ServiceStatusService

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/", methods=["GET"])
@login_required
def index():
    tickets = Ticket.query.order_by(Ticket.created_at.desc()).all()
    total_tickets = len(tickets)
    open_tickets = sum(1 for t in tickets if t.status != "CLOSED")
    awaiting_review = sum(1 for t in tickets if t.status in {"AWAITING_REVIEW", "AWAITING_CLARIFICATION", "NEW"})
    escalated_tickets = sum(1 for t in tickets if t.status == "ESCALATED")

    cat_counts = {
        "VPN_CONNECTIVITY": 0,
        "EMAIL_SETUP": 0,
        "SOFTWARE_ACCESS": 0,
        "UNSUPPORTED": 0,
    }
    for t in tickets:
        key = t.category if t.category in cat_counts else "UNSUPPORTED"
        cat_counts[key] += 1

    services = ServiceStatusService().list_all()
    recent_tickets = tickets[:8]

    return render_template(
        "dashboard.html",
        total_tickets=total_tickets,
        open_tickets=open_tickets,
        awaiting_review=awaiting_review,
        escalated_tickets=escalated_tickets,
        cat_counts=cat_counts,
        services=services,
        recent_tickets=recent_tickets,
    )


@dashboard_bp.route("/review-history", methods=["GET"])
@login_required
def review_history():
    decision_filter = (request.args.get("decision") or "ALL").strip()
    ticket_filter = (request.args.get("ticket_id") or "").strip()

    query = TicketReview.query
    if decision_filter and decision_filter != "ALL":
        query = query.filter(
            (TicketReview.reviewer_decision == decision_filter)
            | (TicketReview.review_status == decision_filter)
        )
    if ticket_filter:
        query = query.filter(TicketReview.ticket_id.ilike(f"%{ticket_filter}%"))

    reviews = query.order_by(TicketReview.reviewed_at.desc()).all()
    return render_template(
        "review_history.html",
        reviews=reviews,
        decision_filter=decision_filter,
        ticket_filter=ticket_filter,
    )


@dashboard_bp.route("/service-health", methods=["GET"])
@login_required
def service_health():
    services = ServiceStatusService().list_all()
    return render_template("service_health.html", services=services)


@dashboard_bp.route("/service-health/update", methods=["POST"])
@login_required
def update_service_health():
    service_name = request.form.get("service_name", "")
    status = request.form.get("status", "OPERATIONAL")
    affected_users = request.form.get("affected_users", "0")
    incident_id = request.form.get("incident_id", "")
    status_message = request.form.get("status_message", "")

    try:
        ServiceStatusService().update_fixture(
            service=service_name,
            status=status,
            affected_users=int(affected_users or 0),
            incident_id=incident_id,
            status_message=status_message,
        )
        flash(f"Updated demo service status for {service_name} to {status}.", "success")
    except Exception as exc:
        flash(f"Could not update service fixture: {exc}", "danger")

    return redirect(url_for("dashboard.service_health"))
