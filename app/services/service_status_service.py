"""Synthetic service-status fixture management service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.extensions import db
from app.models.service_status import ALLOWED_SERVICE_STATUSES, ServiceStatus
from app.tools.get_service_status import get_service_status, normalize_service_name


class ServiceStatusService:
    def list_all(self) -> list[ServiceStatus]:
        return ServiceStatus.query.order_by(ServiceStatus.service_id.asc()).all()

    def get_status(self, service: str, fixture_override: Optional[dict] = None) -> dict:
        return get_service_status(service=service, fixture_override=fixture_override)

    def update_fixture(
        self,
        service: str,
        status: str,
        affected_users: int = 0,
        incident_id: Optional[str] = None,
        status_message: str = "",
    ) -> ServiceStatus:
        canonical = normalize_service_name(service) or service.strip()
        upper_status = status.strip().upper()
        if upper_status not in ALLOWED_SERVICE_STATUSES:
            raise ValueError(f"Unsupported status '{status}'. Must be one of {ALLOWED_SERVICE_STATUSES}.")

        row = ServiceStatus.query.filter(ServiceStatus.service_name.ilike(canonical)).first()
        if row is None:
            raise ValueError(f"Service fixture '{canonical}' not found.")

        row.status = upper_status
        row.affected_users = max(0, int(affected_users))
        row.incident_id = incident_id.strip() if incident_id and incident_id.strip() else None
        row.status_message = status_message.strip()
        row.last_updated = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        db.session.commit()
        return row
