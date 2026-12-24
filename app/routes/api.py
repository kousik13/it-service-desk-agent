"""JSON API blueprint for tickets, synthetic service status, and dashboard analytics."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import login_required

from app.models.ticket import Ticket
from app.services.service_status_service import ServiceStatusService

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"}), 200


@api_bp.route("/tickets", methods=["GET"])
@login_required
def get_tickets():
    category = request.args.get("category")
    status = request.args.get("status")
    query = Ticket.query
    if category:
        query = query.filter(Ticket.category == category)
    if status:
        query = query.filter(Ticket.status == status)
    tickets = query.order_by(Ticket.created_at.desc()).all()
    return jsonify({"count": len(tickets), "tickets": [t.to_dict() for t in tickets]}), 200


@api_bp.route("/service-status", methods=["GET"])
@login_required
def get_service_status_api():
    services = ServiceStatusService().list_all()
    return jsonify({"services": [s.to_dict() for s in services]}), 200


@api_bp.route("/analytics", methods=["GET"])
@login_required
def get_analytics():
    tickets = Ticket.query.all()
    by_category: dict[str, int] = {}
    by_status: dict[str, int] = {}
    by_priority: dict[str, int] = {}
    for t in tickets:
        cat = t.category or "UNCLASSIFIED"
        by_category[cat] = by_category.get(cat, 0) + 1
        by_status[t.status] = by_status.get(t.status, 0) + 1
        by_priority[t.priority] = by_priority.get(t.priority, 0) + 1
    return jsonify(
        {
            "total_tickets": len(tickets),
            "by_category": by_category,
            "by_status": by_status,
            "by_priority": by_priority,
        }
    ), 200
