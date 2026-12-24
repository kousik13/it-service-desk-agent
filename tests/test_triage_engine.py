"""Tests for authoritative Python routing engine (Rules A-F) & response safety validation."""

from __future__ import annotations

from app.services.response_generation_service import validate_generated_response
from app.services.ticket_analysis_service import TicketExtractionResult
from app.services.triage_engine import route_ticket


def test_identical_vpn_ticket_routes_differently_based_on_service_status():
    extraction = TicketExtractionResult(
        category="VPN_CONNECTIVITY",
        symptoms=["VPN is not connecting"],
        platform="Ubuntu",
        application_name="OpenVPN",
        error_text="Authentication failed",
        business_impact="Cannot reach staging environment",
        missing_information=[],
        suggested_clarification_questions=[],
        confidence=0.95,
    )
    runbooks = [{"section_id": "VPN-RUNBOOK-02", "instructions": "Verify MFA token and client cert."}]
    outage_runbooks = [{"section_id": "VPN-RUNBOOK-04", "instructions": "Escalate active VPN outage."}]

    # Scenario 1: Normal Operational VPN
    normal_status = {
        "service": "VPN",
        "status": "OPERATIONAL",
        "affected_users": 0,
        "incident_id": None,
        "message": "Operational",
    }
    decision_normal = route_ticket(extraction, normal_status, runbooks)
    assert decision_normal.action == "SUGGEST_NEXT_STEP"
    assert decision_normal.recommended_queue == "SERVICE_DESK"
    assert decision_normal.allow_client_troubleshooting is True

    # Scenario 2: Identical ticket wording during VPN OUTAGE
    outage_status = {
        "service": "VPN",
        "status": "OUTAGE",
        "affected_users": 120,
        "incident_id": "INC1001",
        "message": "VPN authentication service unavailable",
    }
    decision_outage = route_ticket(extraction, outage_status, outage_runbooks)
    assert decision_outage.action == "ESCALATE_TO_HUMAN"
    assert decision_outage.recommended_queue == "NETWORK_INCIDENT"
    assert decision_outage.allow_client_troubleshooting is False
    assert "INC1001" in (decision_outage.handoff_summary or "")


def test_email_setup_clarification_and_normal_routing():
    vague_email = TicketExtractionResult(
        category="EMAIL_SETUP",
        symptoms=["Unable to configure company email"],
        platform=None,
        application_name="Thunderbird",
        error_text=None,
        missing_information=["operating system", "exact error message"],
        suggested_clarification_questions=["What operating system and error message do you see?"],
        confidence=0.92,
    )
    op_email = {"service": "EMAIL", "status": "OPERATIONAL", "affected_users": 0, "incident_id": None}
    decision = route_ticket(vague_email, op_email, [{"section_id": "EMAIL-RUNBOOK-01"}])
    assert decision.action == "ASK_CLARIFICATION"
    assert decision.recommended_queue == "EMAIL_SUPPORT"


def test_software_access_never_auto_grants_and_asks_justification_or_routes_approval():
    incomplete_access = TicketExtractionResult(
        category="SOFTWARE_ACCESS",
        symptoms=["Need Jira access"],
        application_name="Jira",
        missing_information=["business justification", "manager approval"],
        confidence=0.91,
    )
    op_sw = {"service": "SOFTWARE_ACCESS", "status": "OPERATIONAL", "affected_users": 0, "incident_id": None}
    res_ask = route_ticket(incomplete_access, op_sw, [{"section_id": "SW-RUNBOOK-02"}])
    assert res_ask.action == "ASK_CLARIFICATION"
    assert res_ask.recommended_queue == "APPLICATION_ACCESS"

    approved_access = TicketExtractionResult(
        category="SOFTWARE_ACCESS",
        symptoms=["Need Jira Editor role"],
        application_name="Jira",
        requested_access_level="Standard User",
        business_justification="Sprint planning (Manager approved)",
        missing_information=[],
        confidence=0.94,
    )
    res_std = route_ticket(approved_access, op_sw, [{"section_id": "SW-RUNBOOK-03"}])
    assert res_std.action == "SUGGEST_NEXT_STEP"
    assert res_std.recommended_queue == "APPLICATION_ACCESS"
    assert res_std.allow_client_troubleshooting is False

    admin_access = TicketExtractionResult(
        category="SOFTWARE_ACCESS",
        symptoms=["Need Admin access"],
        application_name="Production Database",
        requested_access_level="Admin",
        business_justification="Emergency production change",
        missing_information=[],
        confidence=0.95,
    )
    res_esc = route_ticket(admin_access, op_sw, [{"section_id": "SW-RUNBOOK-05"}])
    assert res_esc.action == "ESCALATE_TO_HUMAN"
    assert res_esc.recommended_queue == "APPLICATION_ACCESS"


def test_unknown_service_status_never_assumes_operational():
    ext = TicketExtractionResult(
        category="VPN_CONNECTIVITY",
        symptoms=["VPN failing"],
        platform="Ubuntu",
        application_name="OpenVPN",
        error_text="Timeout",
        confidence=0.9,
    )
    unknown_status = {"service": "VPN", "status": "UNKNOWN", "affected_users": 0, "incident_id": None}
    decision = route_ticket(ext, unknown_status, [{"section_id": "VPN-RUNBOOK-01"}])
    assert decision.action in {"ASK_CLARIFICATION", "ESCALATE_TO_HUMAN"}
    assert decision.allow_client_troubleshooting is False


def test_unsupported_category_escalates_to_human_review():
    ext = TicketExtractionResult(category="UNSUPPORTED", symptoms=["Broken laptop hinge"], confidence=0.4)
    decision = route_ticket(ext, {"service": "SOFTWARE_ACCESS", "status": "OPERATIONAL"}, [])
    assert decision.action == "ESCALATE_TO_HUMAN"
    assert decision.recommended_queue == "SERVICE_DESK_REVIEW"


def test_response_validator_rejects_contradiction_or_reinstall_during_outage():
    ext = TicketExtractionResult(category="VPN_CONNECTIVITY", platform="Ubuntu", confidence=0.95)
    outage_status = {"service": "VPN", "status": "OUTAGE", "affected_users": 120, "incident_id": "INC1001"}
    triage = route_ticket(ext, outage_status, [{"section_id": "VPN-RUNBOOK-04"}])

    contradictory_payload = {
        "category": "VPN_CONNECTIVITY",
        "action": "SUGGEST_NEXT_STEP",
        "recommended_queue": "SERVICE_DESK",
        "reason": "Reinstall VPN",
        "evidence_references": ["VPN-RUNBOOK-04"],
        "handoff_summary": "INC1001 active",
        "draft_response": "Please reinstall your OpenVPN client right now to fix it.",
    }
    valid, errors = validate_generated_response(
        contradictory_payload, triage, ["VPN-RUNBOOK-04"], outage_status
    )
    assert valid is False
    assert len(errors) >= 2
