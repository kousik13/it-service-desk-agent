"""Evaluation script separating Python routing evaluation from Groq LLM extraction & generation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.services.response_generation_service import (
    ResponseGenerationService,
    validate_generated_response,
)
from app.services.ticket_analysis_service import (
    TicketAnalysisService,
    TicketExtractionResult,
)
from app.services.triage_engine import route_ticket
from app.tools.search_runbooks import search_runbooks


def _offline_reference_extraction(case: dict) -> TicketExtractionResult:
    """Deterministic extraction baseline used to isolate Python routing evaluation from LLM variance."""
    svc = TicketAnalysisService(api_key="")
    return svc.extract_ticket_info(case["subject"], case["description"], allow_offline_fallback=True)


def run_evaluation(llm_limit: int = 10, skip_llm: bool = False) -> dict:
    dataset_path = ROOT_DIR / "evaluation" / "labeled_tickets.json"
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))

    app = create_app({"SKIP_AUTO_SEED": True})
    analysis_svc = TicketAnalysisService()
    response_svc = ResponseGenerationService()

    # 1. Deterministic Routing + RAG Retrieval Evaluation across all labeled tickets
    route_correct = 0
    category_det_correct = 0
    clarification_total = 0
    clarification_useful = 0
    runbook_checked = 0
    runbook_adherent = 0

    with app.app_context():
        for case in cases:
            det_ext = _offline_reference_extraction(case)
            if det_ext.category == case["expected_category"]:
                category_det_correct += 1

            cat_arg = det_ext.category if det_ext.category in {"VPN_CONNECTIVITY", "EMAIL_SETUP", "SOFTWARE_ACCESS"} else None
            hits = (
                search_runbooks(f"{case['subject']} {case['description']}", category=cat_arg, top_k=4)
                if cat_arg
                else []
            )
            triage = route_ticket(
                extraction=det_ext,
                service_status=case["service_status_fixture"],
                runbook_hits=hits,
            )

            if triage.action == case["expected_action"] and triage.recommended_queue == case["expected_queue"]:
                route_correct += 1
            else:
                print(
                    f"[ROUTE MISMATCH] {case['ticket_id']}: got ({triage.action}, {triage.recommended_queue}), "
                    f"expected ({case['expected_action']}, {case['expected_queue']}) | reason={triage.reason}"
                )

            if case["expected_action"] == "ASK_CLARIFICATION":
                clarification_total += 1
                combined_q = " ".join(triage.clarification_questions + det_ext.missing_information).lower()
                keywords = case.get("expected_clarification_keywords") or []
                if not keywords or any(kw.lower() in combined_q for kw in keywords):
                    clarification_useful += 1

            if case["required_evidence"]:
                runbook_checked += 1
                hit_ids = {h.get("section_id") for h in hits}
                if any(req in hit_ids for req in case["required_evidence"]):
                    runbook_adherent += 1

        # 2. LLM Extraction & Response Adherence Evaluation (separate from Python routing)
        llm_tested = 0
        llm_cat_correct = 0
        llm_route_agreement = 0
        llm_response_adherent = 0

        has_live_key = bool(analysis_svc.api_key and not analysis_svc.api_key.startswith("your_"))
        if not skip_llm and has_live_key and llm_limit > 0:
            print(f"Running live Groq evaluation on {min(llm_limit, len(cases))} cases...", flush=True)
            for idx, case in enumerate(cases[:llm_limit], start=1):
                print(f"  [{idx}/{min(llm_limit, len(cases))}] Evaluating {case['ticket_id']}...", flush=True)
                llm_ext = analysis_svc.extract_ticket_info(
                    subject=case["subject"],
                    description=case["description"],
                    allow_offline_fallback=False,
                )
                llm_tested += 1
                if llm_ext.category == case["expected_category"]:
                    llm_cat_correct += 1

                cat_arg = llm_ext.category if llm_ext.category in {"VPN_CONNECTIVITY", "EMAIL_SETUP", "SOFTWARE_ACCESS"} else None
                hits = (
                    search_runbooks(f"{case['subject']} {case['description']}", category=cat_arg, top_k=4)
                    if cat_arg
                    else []
                )
                triage = route_ticket(
                    extraction=llm_ext,
                    service_status=case["service_status_fixture"],
                    runbook_hits=hits,
                )
                if triage.action == case["expected_action"] and triage.recommended_queue == case["expected_queue"]:
                    llm_route_agreement += 1

                gen = response_svc.generate_response(
                    ticket_id=case["ticket_id"],
                    employee_name="Evaluation User",
                    subject=case["subject"],
                    description=case["description"],
                    extraction=llm_ext,
                    service_status=case["service_status_fixture"],
                    runbook_hits=hits,
                    triage=triage,
                    allow_offline_fallback=True,
                )
                allowed_refs = [h.get("section_id") for h in hits if h.get("section_id")]
                valid, _ = validate_generated_response(
                    gen.model_dump(), triage, allowed_refs, case["service_status_fixture"]
                )
                if valid and gen.action == triage.action and gen.recommended_queue == triage.recommended_queue:
                    llm_response_adherent += 1

    total = len(cases)
    metrics = {
        "total_cases": total,
        "deterministic_category_accuracy": round(category_det_correct / total, 4),
        "python_route_accuracy": round(route_correct / total, 4),
        "useful_clarification_rate": round(clarification_useful / max(1, clarification_total), 4),
        "rag_runbook_adherence_rate": round(runbook_adherent / max(1, runbook_checked), 4),
        "llm_cases_evaluated": llm_tested,
        "llm_category_accuracy": round(llm_cat_correct / llm_tested, 4) if llm_tested else None,
        "llm_end_to_end_route_accuracy": round(llm_route_agreement / llm_tested, 4) if llm_tested else None,
        "llm_response_adherence_rate": round(llm_response_adherent / llm_tested, 4) if llm_tested else None,
    }

    print("\n=== IT Service Desk Triage Agent — Evaluation Report ===")
    print(f"Total Labeled Tickets            : {metrics['total_cases']}")
    print(f"Deterministic Category Accuracy  : {metrics['deterministic_category_accuracy'] * 100:.1f}%")
    print(f"Python Routing Accuracy          : {metrics['python_route_accuracy'] * 100:.1f}%")
    print(f"Useful Clarification Rate        : {metrics['useful_clarification_rate'] * 100:.1f}%")
    print(f"RAG Runbook Evidence Adherence   : {metrics['rag_runbook_adherence_rate'] * 100:.1f}%")
    if llm_tested:
        print(f"Groq LLM Cases Evaluated         : {llm_tested}")
        print(f"Groq LLM Category Accuracy       : {metrics['llm_category_accuracy'] * 100:.1f}%")
        print(f"Groq End-to-End Route Accuracy   : {metrics['llm_end_to_end_route_accuracy'] * 100:.1f}%")
        print(f"Groq Response Validation Pass    : {metrics['llm_response_adherence_rate'] * 100:.1f}%")
    else:
        print("Groq LLM Evaluation              : Skipped (no key or --skip-llm passed)")
    print("======================================================\n")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate IT Service Desk Triage Agent.")
    parser.add_argument("--llm-limit", type=int, default=10, help="Number of labeled tickets to test live against Groq.")
    parser.add_argument("--skip-llm", action="store_true", help="Run only deterministic Python routing and FAISS evaluation.")
    args = parser.parse_args()
    run_evaluation(llm_limit=args.llm_limit, skip_llm=args.skip_llm)
