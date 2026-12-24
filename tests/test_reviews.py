"""Integration tests for Flask auth, ticket creation, human review approval, edit & override."""

from __future__ import annotations

from app.models.ticket import Ticket


def _login(client):
    return client.post(
        "/login",
        data={"username": "rep01", "password": "Support@2026"},
        follow_redirects=True,
    )


def test_dashboard_requires_login_and_serves_authenticated_user(client):
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]

    login_resp = _login(client)
    assert login_resp.status_code == 200
    assert b"Operations Dashboard" in login_resp.data


def test_reviewer_approve_and_mandatory_override_workflow(app, client):
    _login(client)

    with app.app_context():
        ticket = Ticket.query.first()
        assert ticket is not None
        ticket_id = ticket.ticket_id

    # Create a new ticket via POST /tickets/create
    create_resp = client.post(
        "/tickets/create",
        data={
            "employee_id": "EMP-001",
            "subject": "VPN timeout on Ubuntu",
            "description": "OpenVPN timeout connecting to corporate VPN on Ubuntu 22.04.",
            "priority": "HIGH",
        },
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    assert b"VPN timeout on Ubuntu" in create_resp.data

    # Approve seeded ticket
    approve_resp = client.post(
        f"/tickets/{ticket_id}/approve",
        data={"edited_draft": "Approved support draft response.", "reviewer_notes": "Verified runbook."},
        follow_redirects=True,
    )
    assert approve_resp.status_code == 200
    assert b"approved" in approve_resp.data.lower()

    # Override without reason must be rejected
    bad_override = client.post(
        f"/tickets/{ticket_id}/override",
        data={"override_decision": "ESCALATE_TO_HUMAN", "override_reason": ""},
        follow_redirects=True,
    )
    assert bad_override.status_code == 200
    assert b"required" in bad_override.data.lower()

    # Override with mandatory reason succeeds and persists review record
    good_override = client.post(
        f"/tickets/{ticket_id}/override",
        data={
            "override_decision": "ESCALATE_TO_HUMAN",
            "override_reason": "Escalating to network engineers due to repeated regional drops.",
        },
        follow_redirects=True,
    )
    assert good_override.status_code == 200
    assert b"OVERRIDDEN" in good_override.data or b"override" in good_override.data.lower()

    # Check API endpoints
    api_tickets = client.get("/api/tickets")
    assert api_tickets.status_code == 200
    assert api_tickets.get_json()["count"] >= 30

    api_status = client.get("/api/service-status")
    assert api_status.status_code == 200
    assert len(api_status.get_json()["services"]) == 3
