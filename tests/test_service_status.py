"""Tests for get_service_status read-only tool and ServiceStatusService fixtures."""

from __future__ import annotations

import pytest

from app.services.service_status_service import ServiceStatusService
from app.tools.get_service_status import get_service_status


def test_get_service_status_returns_seeded_vpn_fixture(app):
    with app.app_context():
        result = get_service_status("VPN")
        assert result["service"] == "VPN"
        assert result["status"] in {"OPERATIONAL", "DEGRADED", "OUTAGE", "UNKNOWN"}


def test_get_service_status_invalid_service_rejected(app):
    with app.app_context():
        with pytest.raises(ValueError):
            get_service_status("   ")
        res = get_service_status("DROP TABLE tickets;")
        assert res["status"] == "UNKNOWN"


def test_update_service_status_fixture_and_unknown_handling(app):
    with app.app_context():
        svc = ServiceStatusService()
        svc.update_fixture(
            service="VPN",
            status="OUTAGE",
            affected_users=120,
            incident_id="INC1001",
            status_message="VPN authentication service unavailable",
        )
        res = get_service_status("VPN")
        assert res["status"] == "OUTAGE"
        assert res["affected_users"] == 120
        assert res["incident_id"] == "INC1001"
