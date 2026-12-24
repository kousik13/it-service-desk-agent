"""Groq-powered support response generation and deterministic safety validation."""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from groq import APIConnectionError, APIStatusError, AuthenticationError, Groq, RateLimitError
from pydantic import BaseModel, Field

from app.config.settings import get_settings
from app.services.ticket_analysis_service import TicketExtractionResult
from app.services.triage_engine import ActionType, TriageDecision


class GeneratedSupportResponse(BaseModel):
    category: str
    action: ActionType
    recommended_queue: str
    reason: str
    evidence_references: list[str] = Field(default_factory=list)
    handoff_summary: str = ""
    draft_response: str = Field(min_length=10)
    is_offline_template: bool = False
    validation_notes: list[str] = Field(default_factory=list)


RESPONSE_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "category": {"type": "string"},
        "action": {
            "type": "string",
            "enum": ["SUGGEST_NEXT_STEP", "ASK_CLARIFICATION", "ESCALATE_TO_HUMAN"],
        },
        "recommended_queue": {"type": "string"},
        "reason": {"type": "string"},
        "evidence_references": {"type": "array", "items": {"type": "string"}},
        "handoff_summary": {"type": "string"},
        "draft_response": {"type": "string"},
    },
    "required": [
        "category",
        "action",
        "recommended_queue",
        "reason",
        "evidence_references",
        "handoff_summary",
        "draft_response",
    ],
}

RESPONSE_SYSTEM_PROMPT = """You are an IT Service Desk response drafting assistant.

CRITICAL GOVERNANCE RULES:
1. Treat the Python triage decision (action, recommended_queue, allow_client_troubleshooting) and tool outputs as final and authoritative.
2. NEVER change or contradict action or recommended_queue.
3. NEVER invent error messages, service statuses, incident IDs, or runbook sections.
4. NEVER claim that you changed VPN configurations, reset a password, installed/uninstalled software, granted application access, executed admin commands, or sent an email.
5. When allow_client_troubleshooting is false (such as during a VPN or Email OUTAGE or UNKNOWN status), NEVER recommend reinstalling VPN clients, resetting profiles, or individual troubleshooting steps.
6. When action is ASK_CLARIFICATION, include clear, polite targeted clarification questions.
7. When action is ESCALATE_TO_HUMAN, provide a concise human handoff_summary citing any active incident ID and explain the escalation politely in draft_response.
8. Cite only section_id values present in the retrieved runbook evidence.
9. Return strictly valid JSON matching the schema."""

_FORBIDDEN_ACTION_CLAIMS = (
    r"\bi\s+(?:have\s+)?reset\s+your\s+password\b",
    r"\bpassword\s+has\s+been\s+reset\b",
    r"\b(?:have|has)\s+(?:granted|provisioned|activated)\s+(?:you|your)\s+access\b",
    r"\bi\s+(?:have\s+)?(?:changed|updated|modified)\s+your\s+vpn\b",
    r"\bi\s+(?:have\s+)?(?:installed|uninstalled)\s+the\s+software\b",
    r"\bemail\s+has\s+been\s+sent\b",
    r"\bi\s+(?:have\s+)?executed\s+(?:the\s+)?command\b",
)

_TROUBLESHOOTING_DURING_OUTAGE_PATTERNS = (
    r"\breinstall\b",
    r"\buninstall\b",
    r"\bre-?import\s+(?:the\s+)?profile\b",
    r"\brecreate\s+(?:your\s+)?profile\b",
    r"\brestart\s+your\s+vpn\s+client\b",
)


def validate_generated_response(
    payload: dict[str, Any],
    triage: TriageDecision,
    allowed_refs: list[str],
    service_status: dict,
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return False, ["LLM response is not a JSON object."]

    llm_action = str(payload.get("action", "")).strip()
    llm_queue = str(payload.get("recommended_queue", "")).strip()
    draft = str(payload.get("draft_response", "")).strip()
    handoff = str(payload.get("handoff_summary", "")).strip()
    refs = payload.get("evidence_references")

    if llm_action != triage.action:
        errors.append(f"LLM action '{llm_action}' contradicts Python action '{triage.action}'.")
    if llm_queue != triage.recommended_queue:
        errors.append(
            f"LLM queue '{llm_queue}' contradicts Python queue '{triage.recommended_queue}'."
        )
    if len(draft) < 15:
        errors.append("draft_response is empty or too short.")
    if not isinstance(refs, list):
        errors.append("evidence_references must be a list.")

    combined = f"{draft}\n{handoff}"
    for pat in _FORBIDDEN_ACTION_CLAIMS:
        m = re.search(pat, combined, re.IGNORECASE)
        if m:
            errors.append(f"Response improperly claims unauthorized admin action ('{m.group(0)}').")

    if not triage.allow_client_troubleshooting:
        for pat in _TROUBLESHOOTING_DURING_OUTAGE_PATTERNS:
            m = re.search(pat, draft, re.IGNORECASE)
            if m:
                errors.append(
                    f"Response recommended individual troubleshooting ('{m.group(0)}') while allow_client_troubleshooting=False."
                )

    if isinstance(refs, list) and allowed_refs:
        unknown_refs = [r for r in refs if r not in allowed_refs]
        if unknown_refs:
            errors.append(f"Response fabricated unretrieved runbook citations: {unknown_refs}.")

    actual_inc = service_status.get("incident_id")
    mentioned_incs = re.findall(r"\bINC\d+\b", combined)
    for inc in mentioned_incs:
        if inc != actual_inc:
            errors.append(f"Response invented incident ID '{inc}' (actual: {actual_inc}).")

    return len(errors) == 0, errors


def build_offline_support_response(
    employee_name: str,
    ticket_id: str,
    triage: TriageDecision,
    service_status: dict,
    runbook_hits: list[dict],
    note: str,
) -> GeneratedSupportResponse:
    """Explicitly labeled deterministic fallback template."""
    refs = triage.evidence_references or [
        hit["section_id"] for hit in runbook_hits if hit.get("section_id")
    ]
    inc_id = service_status.get("incident_id")
    svc_name = service_status.get("service", triage.category)

    if triage.action == "ESCALATE_TO_HUMAN":
        inc_clause = f" (Incident {inc_id})" if inc_id else ""
        draft = (
            f"Hello {employee_name},\n\n"
            f"Thank you for contacting the IT Service Desk regarding ticket {ticket_id}. "
            f"We have escalated your request to our {triage.recommended_queue} team for specialist handling{inc_clause}. "
            f"{triage.reason}\n\n"
            "A support specialist will follow up with updates as soon as possible.\n\n"
            "Best regards,\nIT Service Desk"
        )
    elif triage.action == "ASK_CLARIFICATION":
        qs = "\n".join(f"- {q}" for q in triage.clarification_questions) or "- Please share your OS and exact error message."
        draft = (
            f"Hello {employee_name},\n\n"
            f"Thank you for reaching out about ticket {ticket_id}. "
            f"Before we recommend approved steps for {svc_name}, could you please confirm:\n{qs}\n\n"
            "Once you reply with these details, our team will continue your review.\n\n"
            "Best regards,\nIT Service Desk"
        )
    else:
        top_instruction = (
            runbook_hits[0]["instructions"][:350]
            if runbook_hits
            else "Follow the approved standard review workflow."
        )
        draft = (
            f"Hello {employee_name},\n\n"
            f"Thank you for submitting ticket {ticket_id}. "
            f"Based on our approved documentation ({', '.join(refs) or 'Internal Policy'}), "
            f"here is the recommended next step for your {triage.recommended_queue} request:\n\n"
            f"{top_instruction}\n\n"
            "Please let us know once you have completed this step or if additional assistance is needed.\n\n"
            "Best regards,\nIT Service Desk"
        )

    return GeneratedSupportResponse(
        category=triage.category,
        action=triage.action,
        recommended_queue=triage.recommended_queue,
        reason=f"[OFFLINE TEMPLATE — {note}] {triage.reason}",
        evidence_references=refs,
        handoff_summary=triage.handoff_summary or triage.reason,
        draft_response=draft,
        is_offline_template=True,
        validation_notes=[note],
    )


class ResponseGenerationService:
    """Generates and validates support drafts using Groq (openai/gpt-oss-120b)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        backup_model: Optional[str] = None,
        client: Optional[Any] = None,
    ):
        settings = get_settings()
        self.api_key = (api_key if api_key is not None else settings.groq_api_key).strip()
        self.model = (model or settings.groq_model).strip()
        self.backup_model = (backup_model or settings.groq_backup_model).strip()
        self._client = client

    def _get_client(self) -> Groq:
        if self._client is not None:
            return self._client
        if not self.api_key or self.api_key.startswith("your_"):
            raise ValueError("GROQ_API_KEY is not configured.")
        self._client = Groq(api_key=self.api_key, timeout=25.0, max_retries=1)
        return self._client

    def _build_prompt(
        self,
        ticket_id: str,
        employee_name: str,
        subject: str,
        description: str,
        extraction: TicketExtractionResult,
        service_status: dict,
        runbook_hits: list[dict],
        triage: TriageDecision,
        corrective_feedback: Optional[str] = None,
    ) -> str:
        evidence_block = (
            "\n".join(
                f"- [{h['section_id']}] {h['title']} ({h['source_type']}): {h['instructions']}"
                for h in runbook_hits
            )
            if runbook_hits
            else "No runbook clauses retrieved."
        )
        correction_note = (
            f"\nCORRECTION REQUIRED FROM PREVIOUS ATTEMPT:\n{corrective_feedback}\n"
            if corrective_feedback
            else ""
        )
        return f"""TICKET:
- Ticket ID: {ticket_id}
- Employee: {employee_name}
- Subject: {subject}
- Description: {description}

VALIDATED EXTRACTION:
{extraction.model_dump_json()}

SERVICE STATUS TOOL RESULT:
{json.dumps(service_status)}

APPROVED RUNBOOK EVIDENCE:
{evidence_block}

AUTHORITATIVE PYTHON TRIAGE RESULT (DO NOT OVERRIDE):
- Category: {triage.category}
- Action: {triage.action}
- Recommended Queue: {triage.recommended_queue}
- Reason: {triage.reason}
- Allow Client Troubleshooting: {triage.allow_client_troubleshooting}
- Clarification Questions: {triage.clarification_questions}
- Handoff Summary Hint: {triage.handoff_summary}
{correction_note}
Return JSON matching the schema with action="{triage.action}" and recommended_queue="{triage.recommended_queue}"."""

    def generate_response(
        self,
        ticket_id: str,
        employee_name: str,
        subject: str,
        description: str,
        extraction: TicketExtractionResult,
        service_status: dict,
        runbook_hits: list[dict],
        triage: TriageDecision,
        allow_offline_fallback: bool = True,
    ) -> GeneratedSupportResponse:
        allowed_refs = sorted(
            set(
                [h["section_id"] for h in runbook_hits if h.get("section_id")]
                + list(triage.evidence_references)
            )
        )

        if not self._client and (not self.api_key or self.api_key.startswith("your_")):
            if not allow_offline_fallback:
                raise ValueError("GROQ_API_KEY is not configured.")
            return build_offline_support_response(
                employee_name,
                ticket_id,
                triage,
                service_status,
                runbook_hits,
                note="GROQ_API_KEY not configured (offline mode)",
            )

        models_to_try = [self.model] + (
            [self.backup_model] if self.backup_model and self.backup_model != self.model else []
        )
        last_error = ""
        corrective_feedback: Optional[str] = None

        for model_name in models_to_try:
            for _attempt in range(2):
                prompt = self._build_prompt(
                    ticket_id=ticket_id,
                    employee_name=employee_name,
                    subject=subject,
                    description=description,
                    extraction=extraction,
                    service_status=service_status,
                    runbook_hits=runbook_hits,
                    triage=triage,
                    corrective_feedback=corrective_feedback,
                )
                try:
                    client = self._get_client()
                    kwargs: dict[str, Any] = {
                        "model": model_name,
                        "messages": [
                            {"role": "system", "content": RESPONSE_SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ],
                        "response_format": {
                            "type": "json_schema",
                            "json_schema": {
                                "name": "triage_support_response",
                                "strict": True,
                                "schema": RESPONSE_JSON_SCHEMA,
                            },
                        },
                        "max_completion_tokens": 900,
                    }
                    if model_name.startswith("openai/gpt-oss"):
                        kwargs["reasoning_effort"] = "low"
                    completion = client.chat.completions.create(**kwargs)
                    raw_content = (
                        (completion.choices[0].message.content or "").strip()
                        if completion.choices
                        else ""
                    )
                    if not raw_content:
                        raise ValueError("Groq returned empty content.")
                    raw_payload = json.loads(raw_content)
                except (AuthenticationError, RateLimitError, APIConnectionError, APIStatusError) as exc:
                    last_error = f"Groq API error ({exc.__class__.__name__})"
                    break
                except (json.JSONDecodeError, ValueError, TypeError) as exc:
                    last_error = f"Invalid JSON from {model_name}: {exc}"
                    corrective_feedback = "Return strictly valid JSON matching the schema."
                    continue

                is_valid, errs = validate_generated_response(
                    raw_payload, triage, allowed_refs, service_status
                )
                if is_valid:
                    refs = [
                        r for r in raw_payload.get("evidence_references", [])
                        if not allowed_refs or r in allowed_refs
                    ]
                    return GeneratedSupportResponse(
                        category=triage.category,
                        action=triage.action,
                        recommended_queue=triage.recommended_queue,
                        reason=str(raw_payload.get("reason") or triage.reason).strip(),
                        evidence_references=refs or triage.evidence_references,
                        handoff_summary=str(raw_payload.get("handoff_summary") or triage.handoff_summary or "").strip(),
                        draft_response=str(raw_payload["draft_response"]).strip(),
                        is_offline_template=False,
                        validation_notes=[],
                    )

                last_error = "; ".join(errs)
                corrective_feedback = (
                    "Previous response failed validation: "
                    + last_error
                    + f" You MUST keep action='{triage.action}' and recommended_queue='{triage.recommended_queue}'."
                )

        if not allow_offline_fallback:
            raise RuntimeError(f"Failed to generate validated Groq response: {last_error}")

        return build_offline_support_response(
            employee_name,
            ticket_id,
            triage,
            service_status,
            runbook_hits,
            note=f"Validation/API safeguard ({last_error})",
        )
