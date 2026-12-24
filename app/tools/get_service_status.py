"""Read-only Tool B: Retrieve synthetic service status from SQLite or controlled fixture."""

from __future__ import annotations

from typing import Optional

from app.models.service_status import ServiceStatus

SERVICE_ALIASES: dict[str, str] = {
    "VPN": "VPN",
    "VPN_CONNECTIVITY": "VPN",
    "OPENVPN": "VPN",
    "EMAIL": "Email",
    "EMAIL_SETUP": "Email",
    "MAIL": "Email",
    "THUNDERBIRD": "Email",
    "SOFTWARE ACCESS": "Software Access",
    "SOFTWARE_ACCESS": "Software Access",
    "SSO": "Software Access",
    "APPLICATION_ACCESS": "Software Access",
}


def normalize_service_name(service: str) -> Optional[str]:
    if not isinstance(service, str):
        return None
    key = service.strip().upper()
    return SERVICE_ALIASES.get(key)


def get_service_status(
    service: str,
    fixture_override: Optional[dict] = None,
) -> dict:
    """Read-only service-status lookup. Never allows the LLM to invent status."""
    if not isinstance(service, str) or not service.strip():
        raise ValueError("Service name must be a non-empty string.")

    canonical = normalize_service_name(service)
    if canonical is None:
        return {
            "service": service.strip(),
            "status": "UNKNOWN",
            "affected_users": 0,
            "incident_id": None,
            "message": f"No synthetic service-status fixture registered for '{service.strip()}'.",
        }

    if fixture_override is not None:
        return {
            "service": canonical,
            "status": str(fixture_override.get("status", "UNKNOWN")).upper(),
            "affected_users": int(fixture_override.get("affected_users", 0) or 0),
            "incident_id": fixture_override.get("incident_id"),
            "message": str(fixture_override.get("message", "Fixture override active.")),
        }

    row = ServiceStatus.query.filter(
        ServiceStatus.service_name.ilike(canonical)
    ).first()
    if row is None:
        return {
            "service": canonical,
            "status": "UNKNOWN",
            "affected_users": 0,
            "incident_id": None,
            "message": f"Service status record missing for {canonical}.",
        }

    return {
        "service": row.service_name,
        "status": row.status,
        "affected_users": row.affected_users,
        "incident_id": row.incident_id,
        "message": row.status_message or "",
        "last_updated": row.last_updated,
    }
