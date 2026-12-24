document_id: RB-EMAIL-001
title: Synthetic Internal Corporate Email Setup Runbook
category: EMAIL_SETUP
source_type: INTERNAL_RUNBOOK
source_url: internal://runbooks/email_setup
approval_status: APPROVED

> **SYNTHETIC COMPANY POLICY:** Fictional internal IT runbook created for Service Desk email troubleshooting and triage.

## [EMAIL-RUNBOOK-01] Approved Thunderbird Corporate Account Setup
For Mozilla Thunderbird on Ubuntu, macOS, or Windows, instruct the employee to use Manual Configuration with their full corporate email address, confirm the operating system and Thunderbird version, and use OAuth2 / company SSO authentication where enabled.

## [EMAIL-RUNBOOK-02] Incoming Mail (IMAP) Configuration Standards
Incoming IMAP server must use `imap.corp-mail.internal` on port **993** with **SSL/TLS** security and normal/OAuth2 authentication. "IMAP connection error" or folder sync stalls commonly stem from port 143 misconfiguration or disabled TLS.

## [EMAIL-RUNBOOK-03] Outgoing Mail (SMTP) Configuration Standards
Outgoing SMTP server must use `smtp.corp-mail.internal` on port **587** with **STARTTLS** (or port 465 SSL/TLS) and authenticated SMTP enabled. "SMTP authentication failed" indicates mismatched username format (must be full email) or outdated local app credentials.

## [EMAIL-RUNBOOK-04] Authentication Errors & Missing Information Triage
If the employee's ticket omits their operating system, email client name, or exact error message, ask targeted clarification questions before recommending server-setting edits. Never instruct the AI or rep to reset account passwords directly.

## [EMAIL-RUNBOOK-05] Email Service Outage & Escalation Criteria
If `get_service_status("Email")` reports `OUTAGE` or `DEGRADED`, escalate immediately to `NETWORK_INCIDENT` or `EMAIL_SUPPORT` with the incident reference rather than asking the user to recreate their Thunderbird profile.
