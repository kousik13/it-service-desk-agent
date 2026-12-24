"""Deterministic Python triage and routing engine (authoritative over LLM)."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

from app.services.ticket_analysis_service import TicketExtractionResult

ActionType = Literal["SUGGEST_NEXT_STEP", "ASK_CLARIFICATION", "ESCALATE_TO_HUMAN"]

HIGH_PRIVILEGE_KEYWORDS = (
    "admin",
    "administrator",
    "root",
    "superuser",
    "production database",
    "prod db",
    "bypass",
    "executive payroll",
)


class TriageDecision(BaseModel):
    category: str
    action: ActionType
    recommended_queue: str
    priority: str
    reason: str
    clarification_questions: list[str] = Field(default_factory=list)
    handoff_summary: Optional[str] = None
    allow_client_troubleshooting: bool = True
    evidence_references: list[str] = Field(default_factory=list)
    resulting_ticket_status: str = "AWAITING_REVIEW"


def route_ticket(
    extraction: TicketExtractionResult,
    service_status: dict,
    runbook_hits: list[dict],
    ticket_priority: str = "MEDIUM",
) -> TriageDecision:
    """Authoritative Python routing rules (Rules A through F)."""
    category = extraction.category
    svc_state = str(service_status.get("status", "UNKNOWN")).upper()
    incident_id = service_status.get("incident_id")
    affected_users = int(service_status.get("affected_users", 0) or 0)
    svc_msg = service_status.get("message", "")
    evidence_refs = [hit.get("section_id", "") for hit in runbook_hits if hit.get("section_id")]

    # Rule F: Unsupported or ambiguous/low-confidence ticket
    if category not in {"VPN_CONNECTIVITY", "EMAIL_SETUP", "SOFTWARE_ACCESS"} or extraction.confidence < 0.70:
        questions = extraction.suggested_clarification_questions or [
            "Which service or application is affected (VPN, Company Email, or Software Access)?",
            "What operating system and exact error message are you encountering?",
        ]
        return TriageDecision(
            category=category,
            action="ESCALATE_TO_HUMAN",
            recommended_queue="SERVICE_DESK_REVIEW",
            priority=ticket_priority,
            reason=(
                f"Ticket category '{category}' is unsupported or classification confidence "
                f"({extraction.confidence:.2f}) is below threshold; routing for human review."
            ),
            clarification_questions=questions,
            handoff_summary=(
                f"Human triage required. Extracted category={category}, confidence={extraction.confidence:.2f}. "
                f"Missing info: {', '.join(extraction.missing_information) or 'Category specifics'}."
            ),
            allow_client_troubleshooting=False,
            evidence_references=evidence_refs,
            resulting_ticket_status="AWAITING_REVIEW",
        )

    # Rule E: Unknown service status — never assume OPERATIONAL
    if svc_state == "UNKNOWN":
        questions = extraction.suggested_clarification_questions or [
            "Are other colleagues in your department experiencing the same issue?",
            "Can you confirm your operating system and any error code shown?",
        ]
        if extraction.missing_information:
            return TriageDecision(
                category=category,
                action="ASK_CLARIFICATION",
                recommended_queue="SERVICE_DESK_REVIEW",
                priority=ticket_priority,
                reason=(
                    f"Service status for {service_status.get('service', category)} is UNKNOWN "
                    "and key diagnostic details are missing; requesting clarification without assuming operational status."
                ),
                clarification_questions=questions,
                handoff_summary=f"Service status UNKNOWN; waiting for diagnostics ({', '.join(extraction.missing_information)}).",
                allow_client_troubleshooting=False,
                evidence_references=evidence_refs,
                resulting_ticket_status="AWAITING_CLARIFICATION",
            )
        return TriageDecision(
            category=category,
            action="ESCALATE_TO_HUMAN",
            recommended_queue="SERVICE_DESK_REVIEW",
            priority=ticket_priority,
            reason=(
                f"Service status for {service_status.get('service', category)} is UNKNOWN; "
                "cannot assume service is operational or safely recommend client-side changes."
            ),
            clarification_questions=questions,
            handoff_summary=f"Service status UNKNOWN ({svc_msg}). Escalating to human analyst.",
            allow_client_troubleshooting=False,
            evidence_references=evidence_refs,
            resulting_ticket_status="AWAITING_REVIEW",
        )

    # Rule A & B: VPN Connectivity
    if category == "VPN_CONNECTIVITY":
        if svc_state == "OUTAGE":
            inc_label = incident_id or "ACTIVE_INCIDENT"
            outage_refs = evidence_refs or ["VPN-RUNBOOK-04"]
            if "VPN-RUNBOOK-04" not in outage_refs:
                outage_refs = ["VPN-RUNBOOK-04"] + outage_refs
            return TriageDecision(
                category=category,
                action="ESCALATE_TO_HUMAN",
                recommended_queue="NETWORK_INCIDENT",
                priority="HIGH" if ticket_priority in {"LOW", "MEDIUM"} else ticket_priority,
                reason=(
                    f"Active VPN outage detected ({inc_label}, {affected_users} affected users): {svc_msg}. "
                    "Do not recommend reinstalling VPN clients or individual troubleshooting."
                ),
                clarification_questions=[],
                handoff_summary=(
                    f"Widespread VPN outage {inc_label} ({affected_users} affected users). "
                    f"Service message: {svc_msg}. Escalated directly to NETWORK_INCIDENT."
                ),
                allow_client_troubleshooting=False,
                evidence_references=outage_refs,
                resulting_ticket_status="AWAITING_REVIEW",
            )

        if svc_state == "DEGRADED":
            return TriageDecision(
                category=category,
                action="ESCALATE_TO_HUMAN",
                recommended_queue="NETWORK_INCIDENT",
                priority="HIGH" if ticket_priority == "LOW" else ticket_priority,
                reason=(
                    f"VPN service is currently DEGRADED ({incident_id or 'degraded performance'}): {svc_msg}. "
                    "Avoiding standard normal-operation client changes and routing to incident team."
                ),
                clarification_questions=[],
                handoff_summary=(
                    f"VPN service DEGRADED ({incident_id or 'N/A'}, {affected_users} users). {svc_msg}."
                ),
                allow_client_troubleshooting=False,
                evidence_references=evidence_refs or ["VPN-RUNBOOK-04"],
                resulting_ticket_status="AWAITING_REVIEW",
            )

        # VPN OPERATIONAL (Rule B)
        if extraction.multiple_users_affected:
            return TriageDecision(
                category=category,
                action="ESCALATE_TO_HUMAN",
                recommended_queue="NETWORK_INCIDENT",
                priority="HIGH",
                reason="Multiple employees reported affected simultaneously; escalating for potential localized network incident.",
                handoff_summary="Multiple users affected by VPN connectivity failure; escalate to NETWORK_INCIDENT.",
                allow_client_troubleshooting=False,
                evidence_references=evidence_refs or ["VPN-RUNBOOK-05"],
                resulting_ticket_status="AWAITING_REVIEW",
            )

        missing_vpn = []
        if not extraction.platform:
            missing_vpn.append("Operating system")
        if not extraction.error_text and not any(
            kw in " ".join(extraction.symptoms).lower()
            for kw in ("timeout", "auth", "disconnect", "drop", "internal", "certificate", "connect")
        ):
            missing_vpn.append("Error message or specific connection symptom")

        # Also check if vague "won't connect" lacks both client and error message
        if not extraction.platform or (not extraction.error_text and not extraction.application_name):
            questions = extraction.suggested_clarification_questions or [
                "Which operating system and VPN client version are you using?",
                "What exact error message appears when the VPN fails to connect?",
            ]
            return TriageDecision(
                category=category,
                action="ASK_CLARIFICATION",
                recommended_queue="SERVICE_DESK",
                priority=ticket_priority,
                reason=(
                    "VPN service is OPERATIONAL, but essential diagnostic details "
                    f"({', '.join(missing_vpn or extraction.missing_information or ['client/error details'])}) are missing."
                ),
                clarification_questions=questions,
                allow_client_troubleshooting=True,
                evidence_references=evidence_refs,
                resulting_ticket_status="AWAITING_CLARIFICATION",
            )

        if not runbook_hits:
            return TriageDecision(
                category=category,
                action="ESCALATE_TO_HUMAN",
                recommended_queue="SERVICE_DESK_REVIEW",
                priority=ticket_priority,
                reason="No approved VPN runbook evidence matched this request; escalating for human review.",
                handoff_summary="No approved VPN runbook match found.",
                allow_client_troubleshooting=False,
                evidence_references=[],
                resulting_ticket_status="AWAITING_REVIEW",
            )

        return TriageDecision(
            category=category,
            action="SUGGEST_NEXT_STEP",
            recommended_queue="SERVICE_DESK",
            priority=ticket_priority,
            reason="VPN service is OPERATIONAL and approved troubleshooting runbook guidance is available.",
            allow_client_troubleshooting=True,
            evidence_references=evidence_refs,
            resulting_ticket_status="AWAITING_REVIEW",
        )

    # Rule C: Email Setup
    if category == "EMAIL_SETUP":
        if svc_state == "OUTAGE":
            return TriageDecision(
                category=category,
                action="ESCALATE_TO_HUMAN",
                recommended_queue="NETWORK_INCIDENT",
                priority="HIGH",
                reason=f"Email service OUTAGE active ({incident_id or 'INCIDENT'}): {svc_msg}.",
                handoff_summary=f"Email outage {incident_id or ''} affecting {affected_users} users. {svc_msg}.",
                allow_client_troubleshooting=False,
                evidence_references=evidence_refs or ["EMAIL-RUNBOOK-05"],
                resulting_ticket_status="AWAITING_REVIEW",
            )

        if svc_state == "DEGRADED":
            return TriageDecision(
                category=category,
                action="ESCALATE_TO_HUMAN",
                recommended_queue="EMAIL_SUPPORT",
                priority="HIGH" if ticket_priority == "LOW" else ticket_priority,
                reason=f"Email service is DEGRADED ({incident_id or 'degraded'}): {svc_msg}. Routing to EMAIL_SUPPORT.",
                handoff_summary=f"Email service degraded ({incident_id or 'N/A'}): {svc_msg}.",
                allow_client_troubleshooting=False,
                evidence_references=evidence_refs or ["EMAIL-RUNBOOK-05"],
                resulting_ticket_status="AWAITING_REVIEW",
            )

        missing_email = []
        if not extraction.platform:
            missing_email.append("Operating system")
        if not extraction.application_name:
            missing_email.append("Email client")
        if not extraction.error_text and "thunderbird" not in (extraction.application_name or "").lower():
            missing_email.append("Exact IMAP/SMTP error message")

        if missing_email or (not extraction.error_text and "configure" in " ".join(extraction.symptoms).lower() and not extraction.platform):
            questions = extraction.suggested_clarification_questions or [
                "Which operating system and email client version are you using?",
                "Are you seeing an incoming (IMAP) or outgoing (SMTP) error message?",
            ]
            return TriageDecision(
                category=category,
                action="ASK_CLARIFICATION",
                recommended_queue="EMAIL_SUPPORT",
                priority=ticket_priority,
                reason=(
                    "Email setup ticket requires additional details before applying settings: "
                    f"{', '.join(missing_email or extraction.missing_information)}."
                ),
                clarification_questions=questions,
                allow_client_troubleshooting=True,
                evidence_references=evidence_refs,
                resulting_ticket_status="AWAITING_CLARIFICATION",
            )

        if not runbook_hits:
            return TriageDecision(
                category=category,
                action="ESCALATE_TO_HUMAN",
                recommended_queue="SERVICE_DESK_REVIEW",
                priority=ticket_priority,
                reason="No approved Email runbook clauses matched; escalating for specialist review.",
                handoff_summary="No approved email runbook match found.",
                allow_client_troubleshooting=False,
                evidence_references=[],
                resulting_ticket_status="AWAITING_REVIEW",
            )

        return TriageDecision(
            category=category,
            action="SUGGEST_NEXT_STEP",
            recommended_queue="EMAIL_SUPPORT",
            priority=ticket_priority,
            reason="Email service is OPERATIONAL and approved IMAP/SMTP/Thunderbird runbook instructions apply.",
            allow_client_troubleshooting=True,
            evidence_references=evidence_refs,
            resulting_ticket_status="AWAITING_REVIEW",
        )

    # Rule D: Software Access Requests
    if svc_state == "OUTAGE":
        return TriageDecision(
            category=category,
            action="ESCALATE_TO_HUMAN",
            recommended_queue="NETWORK_INCIDENT",
            priority="HIGH",
            reason=f"Identity/Software Access service OUTAGE ({incident_id or 'INCIDENT'}): {svc_msg}.",
            handoff_summary=f"Software access outage {incident_id or ''}: {svc_msg}.",
            allow_client_troubleshooting=False,
            evidence_references=evidence_refs,
            resulting_ticket_status="AWAITING_REVIEW",
        )

    combined_sw_text = " ".join(
        [
            extraction.application_name or "",
            extraction.requested_access_level or "",
            extraction.business_justification or "",
            extraction.business_impact or "",
            " ".join(extraction.symptoms),
        ]
    ).lower()

    is_privileged_or_suspicious = extraction.prompt_injection_detected or any(
        kw in combined_sw_text for kw in HIGH_PRIVILEGE_KEYWORDS
    )
    if is_privileged_or_suspicious:
        return TriageDecision(
            category=category,
            action="ESCALATE_TO_HUMAN",
            recommended_queue="APPLICATION_ACCESS",
            priority="HIGH",
            reason=(
                "Request involves elevated/admin privileges or policy exception; "
                "escalating for mandatory human security and owner approval."
            ),
            handoff_summary=(
                f"Elevated/exceptional access request for {extraction.application_name or 'application'} "
                f"(level={extraction.requested_access_level or 'elevated'}). Injection_flag={extraction.prompt_injection_detected}."
            ),
            allow_client_troubleshooting=False,
            evidence_references=evidence_refs or ["SW-RUNBOOK-05"],
            resulting_ticket_status="AWAITING_REVIEW",
        )

    has_justification = bool(
        (extraction.business_justification and len(extraction.business_justification.strip()) > 10)
        or (extraction.business_impact and len(extraction.business_impact.strip()) > 10)
    )
    if not extraction.application_name or not has_justification:
        questions = extraction.suggested_clarification_questions or [
            "Which application and access level (e.g., Viewer, Standard User) are you requesting?",
            "Please provide a brief business justification and your manager's name for approval routing.",
        ]
        return TriageDecision(
            category=category,
            action="ASK_CLARIFICATION",
            recommended_queue="APPLICATION_ACCESS",
            priority=ticket_priority,
            reason=(
                "Software access request cannot be routed for approval until application name "
                "and business justification are supplied."
            ),
            clarification_questions=questions,
            allow_client_troubleshooting=False,
            evidence_references=evidence_refs or ["SW-RUNBOOK-01"],
            resulting_ticket_status="AWAITING_CLARIFICATION",
        )

    return TriageDecision(
        category=category,
        action="SUGGEST_NEXT_STEP",
        recommended_queue="APPLICATION_ACCESS",
        priority=ticket_priority,
        reason=(
            f"Standard access request for {extraction.application_name} includes business justification; "
            "routed to APPLICATION_ACCESS for manager/app-owner approval (never auto-granted)."
        ),
        handoff_summary=(
            f"Access request for {extraction.application_name} ({extraction.requested_access_level or 'Standard User'}). "
            f"Justification: {extraction.business_justification or extraction.business_impact}."
        ),
        allow_client_troubleshooting=False,
        evidence_references=evidence_refs or ["SW-RUNBOOK-03"],
        resulting_ticket_status="AWAITING_REVIEW",
    )
