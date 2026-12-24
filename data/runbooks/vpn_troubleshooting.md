document_id: RB-VPN-001
title: Synthetic Internal VPN Troubleshooting Runbook
category: VPN_CONNECTIVITY
source_type: INTERNAL_RUNBOOK
source_url: internal://runbooks/vpn_troubleshooting
approval_status: APPROVED

> **SYNTHETIC COMPANY POLICY:** Fictional internal IT runbook created for Service Desk triage training and decision support.

## [VPN-RUNBOOK-01] Baseline Connectivity & Network Checks
Before modifying any VPN client settings, confirm the employee has active internet connectivity, check whether they are on a captive-portal hotel/airport Wi-Fi network blocking UDP port 1194 or TCP 443, and verify the operating system (Ubuntu, macOS, or Windows) and VPN client name (OpenVPN, GlobalProtect, or WireGuard).

## [VPN-RUNBOOK-02] VPN Authentication & MFA Troubleshooting
For "Authentication failed" or "TLS handshake failed" errors when VPN service status is OPERATIONAL: verify the employee's SSO/MFA token is not expired, confirm their corporate directory group membership for remote VPN access, and instruct them to re-enter credentials with the current MFA code. Never instruct support agents to reset passwords automatically.

## [VPN-RUNBOOK-03] VPN Client Configuration Verification (Ubuntu / Desktop)
When the VPN service is OPERATIONAL and credentials are valid, verify the active OpenVPN/NetworkManager profile imports the current `corp-vpn-2026.ovpn` bundle, DNS split-tunneling is enabled for internal domains, and outdated local profiles are refreshed only when no service incident is active.

## [VPN-RUNBOOK-04] Widespread VPN Outage & Degraded Service Protocol
If `get_service_status("VPN")` reports `OUTAGE` or `DEGRADED`, do NOT instruct employees to reinstall VPN clients or perform individual profile resets. Immediately escalate the ticket to `NETWORK_INCIDENT` (`ESCALATE_TO_HUMAN`), cite the active incident ID (e.g., `INC1001`), and inform the employee that infrastructure engineering is investigating.

## [VPN-RUNBOOK-05] Escalation Criteria for Individual VPN Failures
Escalate to `NETWORK_INCIDENT` or `SERVICE_DESK` Tier-2 if: multiple employees in the same office/subnet report simultaneous failures, gateway routing tables fail after credential verification, or service status is `UNKNOWN` and initial diagnostics are inconclusive.
