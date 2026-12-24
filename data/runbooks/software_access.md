document_id: RB-SW-001
title: Synthetic Internal Software Access & Authorization Runbook
category: SOFTWARE_ACCESS
source_type: INTERNAL_RUNBOOK
source_url: internal://runbooks/software_access
approval_status: APPROVED

> **SYNTHETIC COMPANY POLICY:** Fictional internal IT policy governing application access requests and least-privilege review.

## [SW-RUNBOOK-01] Standard Software Access Request Intake
Every software access request must identify: (1) the target application name (e.g., Jira, CRM, GitLab, BI Portal), (2) the requested access level (Viewer, Standard User, Project Admin), and (3) a clear business justification. Missing details require targeted clarification (`ASK_CLARIFICATION`).

## [SW-RUNBOOK-02] Business Justification & Least-Privilege Policy
Access is provisioned strictly on a least-privilege basis. Standard user roles require manager acknowledgment; elevated/admin roles or production database permissions require formal security and team-lead review (`ESCALATE_TO_HUMAN`).

## [SW-RUNBOOK-03] Approval Workflow & Routing to Application Access
Neither the AI assistant nor automated rules may grant application access or assign software licenses. Qualified requests with complete business justification and standard role scope must be routed to `APPLICATION_ACCESS` with instructions for manager/app-owner sign-off.

## [SW-RUNBOOK-04] License Unavailability & Permission Denied Errors
When an existing user encounters "Permission denied" or "Software license unavailable", verify whether they belong to the required department role group and route to `APPLICATION_ACCESS` for license pool check.

## [SW-RUNBOOK-05] Exceptional or Unauthorized Access Escalation
Requests seeking administrative/root privileges, cross-department financial/HR access without executive approval, or conflicting compliance roles must be flagged `ESCALATE_TO_HUMAN` to `APPLICATION_ACCESS` for security review.
