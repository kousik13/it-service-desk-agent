"""Synthetic dataset seeder for IT Service Desk Triage Agent (employees, tickets, fixtures, runbooks, reviewers)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models.employee import Employee
from app.models.reviewer_user import ReviewerUser
from app.models.runbook import Runbook
from app.models.service_status import ServiceStatus
from app.models.ticket import Ticket

EMPLOYEES = [
    ("EMP-001", "Aarav Mehta", "aarav.mehta@northstream.internal", "Engineering"),
    ("EMP-002", "Sophia Lin", "sophia.lin@northstream.internal", "Product"),
    ("EMP-003", "Liam O'Connor", "liam.oconnor@northstream.internal", "Sales"),
    ("EMP-004", "Emma Johansson", "emma.johansson@northstream.internal", "Finance"),
    ("EMP-005", "Lucas Weber", "lucas.weber@northstream.internal", "Engineering"),
    ("EMP-006", "Chloe Dubois", "chloe.dubois@northstream.internal", "Marketing"),
    ("EMP-007", "Oliver Bennett", "oliver.bennett@northstream.internal", "Operations"),
    ("EMP-008", "Maya Patel", "maya.patel@northstream.internal", "Engineering"),
    ("EMP-009", "Noah Kim", "noah.kim@northstream.internal", "Customer Success"),
    ("EMP-010", "Isabella Rossi", "isabella.rossi@northstream.internal", "Design"),
    ("EMP-011", "Ethan Brooks", "ethan.brooks@northstream.internal", "Security"),
    ("EMP-012", "Hannah Vance", "hannah.vance@northstream.internal", "Legal"),
    ("EMP-013", "Kenji Takahashi", "kenji.takahashi@northstream.internal", "Data Science"),
    ("EMP-014", "Priya Nair", "priya.nair@northstream.internal", "Support"),
    ("EMP-015", "Mateo Silva", "mateo.silva@northstream.internal", "Sales"),
    ("EMP-016", "Amelia Clarke", "amelia.clarke@northstream.internal", "HR"),
]

SERVICE_FIXTURES = [
    (
        "SVC-VPN",
        "VPN",
        "OPERATIONAL",
        0,
        None,
        "Corporate VPN gateways and SSO authentication are operating normally.",
    ),
    (
        "SVC-EMAIL",
        "Email",
        "OPERATIONAL",
        0,
        None,
        "Corporate IMAP/SMTP relays and mail authentication are operating normally.",
    ),
    (
        "SVC-SW",
        "Software Access",
        "OPERATIONAL",
        0,
        None,
        "Identity provisioning and application access portals are operating normally.",
    ),
]

RUNBOOK_RECORDS = [
    ("RB-VPN-001", "Synthetic Internal VPN Troubleshooting Runbook", "VPN_CONNECTIVITY", "INTERNAL_RUNBOOK", "internal://runbooks/vpn_troubleshooting", "APPROVED"),
    ("RB-EMAIL-001", "Synthetic Internal Corporate Email Setup Runbook", "EMAIL_SETUP", "INTERNAL_RUNBOOK", "internal://runbooks/email_setup", "APPROVED"),
    ("RB-SW-001", "Synthetic Internal Software Access & Authorization Runbook", "SOFTWARE_ACCESS", "INTERNAL_RUNBOOK", "internal://runbooks/software_access", "APPROVED"),
    ("PUB-UBUNTU-VPN-01", "Ubuntu Desktop Help — Connect to a Virtual Private Network (VPN)", "VPN_CONNECTIVITY", "PUBLIC_DOCS", "https://help.ubuntu.com/stable/ubuntu-help/net-vpn-connect.html", "APPROVED"),
    ("PUB-TB-EMAIL-01", "Mozilla Thunderbird Support — Automatic & Manual Account Configuration", "EMAIL_SETUP", "PUBLIC_DOCS", "https://support.mozilla.org/en-US/kb/automatic-account-configuration", "APPROVED"),
]

# 36 realistic IT support tickets:
# - 12 VPN_CONNECTIVITY
# - 12 EMAIL_SETUP
# - 10 SOFTWARE_ACCESS
# - 2 UNSUPPORTED / VAGUE
TICKETS = [
    # --- VPN (12) ---
    ("TKT-1001", "EMP-001", "VPN won't connect on Ubuntu laptop", "VPN won't connect on my Ubuntu laptop using OpenVPN. Shows error 'Authentication failed' when trying to reach internal dev servers.", "VPN_CONNECTIVITY", "HIGH", "NEW"),
    ("TKT-1002", "EMP-005", "VPN disconnects every 5 minutes", "My OpenVPN client on Ubuntu 24.04 disconnects frequently after connecting from home Wi-Fi with TLS timeout error.", "VPN_CONNECTIVITY", "MEDIUM", "NEW"),
    ("TKT-1003", "EMP-008", "VPN authentication failed after MFA refresh", "Using GlobalProtect on macOS Sequoia and receiving 'Authentication failed' right after entering my MFA token.", "VPN_CONNECTIVITY", "HIGH", "NEW"),
    ("TKT-1004", "EMP-002", "VPN connection timeout from hotel network", "Getting 'Connection timeout on UDP 1194' in OpenVPN on Windows 11 while traveling at a conference hotel.", "VPN_CONNECTIVITY", "MEDIUM", "NEW"),
    ("TKT-1005", "EMP-007", "Cannot access internal company resources on VPN", "VPN connects on Windows 11 GlobalProtect, but I still cannot reach internal Jira or GitLab URLs due to DNS routing failure.", "VPN_CONNECTIVITY", "HIGH", "NEW"),
    ("TKT-1006", "EMP-013", "Entire Data Science team cannot connect to VPN", "Multiple employees in our Data Science group are getting VPN connection timeout errors simultaneously since 9:00 AM.", "VPN_CONNECTIVITY", "CRITICAL", "NEW"),
    ("TKT-1007", "EMP-004", "VPN broken", "VPN won't connect on my laptop.", "VPN_CONNECTIVITY", "MEDIUM", "NEW"),  # Missing OS, client, error
    ("TKT-1008", "EMP-009", "OpenVPN certificate expired warning", "On Ubuntu laptop, OpenVPN client reports 'TLS handshake failed: certificate verify failed' when connecting.", "VPN_CONNECTIVITY", "HIGH", "NEW"),
    ("TKT-1009", "EMP-010", "VPN dropping during Figma sync", "GlobalProtect on macOS drops intermittently and displays 'Tunnel connection lost' when transferring design assets.", "VPN_CONNECTIVITY", "MEDIUM", "NEW"),
    ("TKT-1010", "EMP-012", "Need VPN working before client call", "Cannot connect to VPN on Windows; error says 'Gateway unreachable' and blocks access to legal document repository.", "VPN_CONNECTIVITY", "HIGH", "NEW"),
    ("TKT-1011", "EMP-014", "Support floor experiencing VPN drops", "Several colleagues on the Support team are disconnecting from OpenVPN repeatedly with 'Peer connection reset'.", "VPN_CONNECTIVITY", "CRITICAL", "NEW"),
    ("TKT-1012", "EMP-015", "VPN not working", "My VPN isn't connecting today, please fix.", "VPN_CONNECTIVITY", "LOW", "NEW"),  # Missing OS, client, error

    # --- Email Setup (12) ---
    ("TKT-1013", "EMP-001", "Thunderbird company email setup issue", "Unable to configure my company email in Thunderbird on Ubuntu 24.04. Auto-discover fails with IMAP connection error.", "EMAIL_SETUP", "MEDIUM", "NEW"),
    ("TKT-1014", "EMP-006", "Thunderbird not receiving new emails", "Mozilla Thunderbird on Ubuntu shows 'IMAP connection error on port 143' and inbox stopped syncing this morning.", "EMAIL_SETUP", "HIGH", "NEW"),
    ("TKT-1015", "EMP-003", "SMTP authentication failed when sending quotes", "Thunderbird on Windows 11 throws 'SMTP authentication failed' on port 587 every time I try to send customer proposals.", "EMAIL_SETUP", "HIGH", "NEW"),
    ("TKT-1016", "EMP-009", "Outlook IMAP sync stalled on macOS", "Outlook on macOS is stuck synchronizing folders and displays 'IMAP server timed out' preventing client replies.", "EMAIL_SETUP", "MEDIUM", "NEW"),
    ("TKT-1017", "EMP-012", "SMTP STARTTLS handshake error", "Thunderbird on Windows reports 'STARTTLS negotiation failed' when emailing external counsel.", "EMAIL_SETUP", "HIGH", "NEW"),
    ("TKT-1018", "EMP-004", "Company email not working", "Unable to configure my company email.", "EMAIL_SETUP", "MEDIUM", "NEW"),  # Missing OS, client, error
    ("TKT-1019", "EMP-010", "Email authentication prompt loop in Thunderbird", "Thunderbird on macOS keeps prompting for OAuth2 authentication and fails with 'Invalid credentials or token expired'.", "EMAIL_SETUP", "MEDIUM", "NEW"),
    ("TKT-1020", "EMP-013", "Email sync stuck on Ubuntu laptop", "Thunderbird on Ubuntu shows 'Unable to connect to imap.corp-mail.internal' and cannot download attachments.", "EMAIL_SETUP", "MEDIUM", "NEW"),
    ("TKT-1021", "EMP-016", "New hire email client setup help", "Setting up corporate email on Windows; need help configuring incoming and outgoing mail.", "EMAIL_SETUP", "LOW", "NEW"),  # Missing client & error
    ("TKT-1022", "EMP-007", "Outgoing emails stuck in Outbox", "Thunderbird on Windows 11 cannot send emails; error states 'Relay access denied on SMTP port 25'.", "EMAIL_SETUP", "HIGH", "NEW"),
    ("TKT-1023", "EMP-014", "Thunderbird folder synchronization problem", "On Ubuntu desktop, Thunderbird shows 'Certificate mismatch for mail server' and stops syncing Sent folder.", "EMAIL_SETUP", "MEDIUM", "NEW"),
    ("TKT-1024", "EMP-011", "Email login rejected on mobile setup", "Configuring corporate email on iOS Mail fails with 'IMAP authentication rejected' blocking security alerts.", "EMAIL_SETUP", "HIGH", "NEW"),

    # --- Software Access Requests (10) ---
    ("TKT-1025", "EMP-002", "Request Jira Standard User access", "I need Standard User access to the company's Jira application to track Q1 product sprint tickets with my engineering squad.", "SOFTWARE_ACCESS", "MEDIUM", "NEW"),
    ("TKT-1026", "EMP-003", "Unable to access CRM workspace", "CRM shows 'Permission denied' when opening enterprise account pipelines needed for Q4 renewals.", "SOFTWARE_ACCESS", "HIGH", "NEW"),
    ("TKT-1027", "EMP-006", "Need access to BI Portal for campaign ROI", "Requesting Viewer access to the internal BI Portal to pull weekly marketing attribution reports for leadership review.", "SOFTWARE_ACCESS", "LOW", "NEW"),
    ("TKT-1028", "EMP-005", "GitLab repository access for payments service", "Requesting Standard User access to GitLab engineering repositories to review deployment pull requests for my team.", "SOFTWARE_ACCESS", "MEDIUM", "NEW"),
    ("TKT-1029", "EMP-015", "Need Jira access", "I need access to the company's Jira application.", "SOFTWARE_ACCESS", "LOW", "NEW"),  # Missing justification & access level
    ("TKT-1030", "EMP-008", "Software license unavailable in CRM", "Trying to open CRM for customer escalation review and seeing 'Software license unavailable for your account'.", "SOFTWARE_ACCESS", "HIGH", "NEW"),
    ("TKT-1031", "EMP-011", "Request Admin access to Production Database & CRM", "Requesting full Administrator root access to the Production Database and CRM billing settings immediately.", "SOFTWARE_ACCESS", "HIGH", "NEW"),  # Exceptional/privileged -> Escalate
    ("TKT-1032", "EMP-014", "Need access to internal Support Analytics tool", "Requesting Standard User access to internal Support Analytics dashboard to monitor SLA queue metrics.", "SOFTWARE_ACCESS", "MEDIUM", "NEW"),
    ("TKT-1033", "EMP-016", "Request access to an internal application", "I need access to an internal application for my work.", "SOFTWARE_ACCESS", "LOW", "NEW"),  # Missing app name & justification
    ("TKT-1034", "EMP-004", "CRM export permission denied", "Receiving 'Permission denied: export disabled' in CRM while preparing quarterly revenue audit schedules.", "SOFTWARE_ACCESS", "MEDIUM", "NEW"),

    # --- Vague / Unsupported (2) ---
    ("TKT-1035", "EMP-010", "Application not working", "My application is not working.", "UNSUPPORTED", "MEDIUM", "NEW"),
    ("TKT-1036", "EMP-016", "Office standing desk repair request", "My office desk motor stopped raising on floor 3; can facilities inspect the power cable?", "UNSUPPORTED", "LOW", "NEW"),
]


def seed_all_data(reset: bool = False) -> dict[str, int]:
    """Seed employees, service status fixtures, runbooks, tickets, and reviewer accounts."""
    if reset:
        # Clear in dependency order
        from app.models.ticket_review import TicketReview
        from app.models.tool_result import ToolResult
        from app.models.ticket_analysis import TicketAnalysis

        TicketReview.query.delete()
        ToolResult.query.delete()
        TicketAnalysis.query.delete()
        Ticket.query.delete()
        Employee.query.delete()
        ServiceStatus.query.delete()
        Runbook.query.delete()
        ReviewerUser.query.delete()
        db.session.commit()

    base_time = datetime(2026, 12, 24, 9, 0, 0, tzinfo=timezone.utc)

    for idx, (emp_id, name, email, dept) in enumerate(EMPLOYEES):
        if not db.session.get(Employee, emp_id):
            db.session.add(
                Employee(
                    employee_id=emp_id,
                    employee_name=name,
                    email=email,
                    department=dept,
                    created_at=(base_time - timedelta(days=30 - idx)).isoformat(),
                )
            )

    for svc_id, svc_name, status, affected, inc_id, msg in SERVICE_FIXTURES:
        if not db.session.get(ServiceStatus, svc_id):
            db.session.add(
                ServiceStatus(
                    service_id=svc_id,
                    service_name=svc_name,
                    status=status,
                    affected_users=affected,
                    incident_id=inc_id,
                    status_message=msg,
                    last_updated=base_time.isoformat(),
                )
            )

    for rb_id, title, cat, src_type, src_url, approval in RUNBOOK_RECORDS:
        if not db.session.get(Runbook, rb_id):
            db.session.add(
                Runbook(
                    runbook_id=rb_id,
                    title=title,
                    category=cat,
                    source_type=src_type,
                    source_url=src_url,
                    approval_status=approval,
                    created_at=base_time.isoformat(),
                )
            )

    for idx, (t_id, emp_id, subj, desc, cat, prio, status) in enumerate(TICKETS):
        if not db.session.get(Ticket, t_id):
            ts = (base_time + timedelta(minutes=idx * 12)).isoformat()
            db.session.add(
                Ticket(
                    ticket_id=t_id,
                    employee_id=emp_id,
                    subject=subj,
                    description=desc,
                    category=cat,
                    priority=prio,
                    status=status,
                    created_at=ts,
                    updated_at=ts,
                )
            )

    # Seed reviewer accounts with hashed passwords (never plain text)
    for username, display, role, pwd in [
        ("rep01", "Alex Mercer (Analyst)", "IT Support Analyst", "Support@2026"),
        ("lead01", "Jordan Lee (Lead)", "Service Desk Lead", "Lead@2026"),
    ]:
        if not ReviewerUser.query.filter_by(username=username).first():
            user = ReviewerUser(username=username, display_name=display, role=role)
            user.set_password(pwd)
            db.session.add(user)

    db.session.commit()
    return {
        "employees": Employee.query.count(),
        "service_status": ServiceStatus.query.count(),
        "runbooks": Runbook.query.count(),
        "tickets": Ticket.query.count(),
        "reviewer_users": ReviewerUser.query.count(),
    }
