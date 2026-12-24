"""Human reviewer action routes: approve, edit draft, escalate, override."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models.ticket import Ticket
from app.services.review_service import ReviewService

reviews_bp = Blueprint("reviews", __name__)


def _reviewer_identity() -> str:
    return getattr(current_user, "display_name", None) or getattr(current_user, "username", "Reviewer")


@reviews_bp.route("/tickets/<ticket_id>/approve", methods=["POST"])
@login_required
def approve_ticket(ticket_id: str):
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        flash(f"Ticket {ticket_id} not found.", "danger")
        return redirect(url_for("tickets.list_tickets"))

    edited_draft = request.form.get("edited_draft")
    reviewer_notes = request.form.get("reviewer_notes")
    ReviewService().approve_ticket(
        ticket=ticket,
        reviewer_name=_reviewer_identity(),
        edited_draft=edited_draft,
        reviewer_notes=reviewer_notes,
    )
    flash(f"Ticket {ticket_id} approved (local case state updated to {ticket.status}).", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))


@reviews_bp.route("/tickets/<ticket_id>/edit", methods=["POST"])
@login_required
def edit_ticket_draft(ticket_id: str):
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        flash(f"Ticket {ticket_id} not found.", "danger")
        return redirect(url_for("tickets.list_tickets"))

    edited_draft = (request.form.get("edited_draft") or "").strip()
    reviewer_notes = request.form.get("reviewer_notes")
    if not edited_draft:
        flash("Draft response cannot be empty.", "danger")
        return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))

    ReviewService().save_draft_edit(
        ticket=ticket,
        reviewer_name=_reviewer_identity(),
        edited_draft=edited_draft,
        reviewer_notes=reviewer_notes,
    )
    flash("Saved reviewer draft edits.", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))


@reviews_bp.route("/tickets/<ticket_id>/escalate", methods=["POST"])
@login_required
def escalate_ticket(ticket_id: str):
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        flash(f"Ticket {ticket_id} not found.", "danger")
        return redirect(url_for("tickets.list_tickets"))

    reviewer_notes = request.form.get("reviewer_notes") or "Escalated manually by support analyst."
    edited_draft = request.form.get("edited_draft")
    ReviewService().escalate_ticket(
        ticket=ticket,
        reviewer_name=_reviewer_identity(),
        reviewer_notes=reviewer_notes,
        edited_draft=edited_draft,
    )
    flash(f"Ticket {ticket_id} escalated to human specialist queue.", "warning")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))


@reviews_bp.route("/tickets/<ticket_id>/override", methods=["POST"])
@login_required
def override_ticket(ticket_id: str):
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        flash(f"Ticket {ticket_id} not found.", "danger")
        return redirect(url_for("tickets.list_tickets"))

    override_decision = (request.form.get("override_decision") or "").strip()
    override_reason = (request.form.get("override_reason") or "").strip()
    edited_draft = request.form.get("edited_draft")

    try:
        ReviewService().override_ticket(
            ticket=ticket,
            reviewer_name=_reviewer_identity(),
            override_decision=override_decision,
            override_reason=override_reason,
            edited_draft=edited_draft,
        )
        flash(f"Recorded override for {ticket_id} -> {override_decision}.", "info")
    except ValueError as exc:
        flash(str(exc), "danger")

    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))
