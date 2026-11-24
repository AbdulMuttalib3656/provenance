from __future__ import annotations
import os
import time
from pathlib import Path
from ...config import ROOT_DIR, get_settings
from ...core.contracts import load_contract
from .base import MethodResult, MethodFinding, VerificationStatus

def run_t3_l_verification(project_id: str, version: str = "1", timeout_s: int = 30) -> MethodResult:
    t0 = time.perf_counter()
    from ...core.projects import get_project_dir

    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        return MethodResult(
            method="t3-l",
            status=VerificationStatus.ERROR,
            error_message=f"Project directory '{project_id}' does not exist",
            duration_s=0.0
        )

    contract_path = p_dir / "provenance.yaml"
    contract = load_contract(contract_path)
    if not contract:
        return MethodResult(
            method="t3-l",
            status=VerificationStatus.ERROR,
            error_message=f"No valid provenance.yaml contract found for '{project_id}'",
            duration_s=time.perf_counter() - t0
        )

    # Perform offline formalization and contract invariant validation
    offline_validations = []
    for inv in contract.invariants:
        is_valid = bool(inv.id and inv.description and inv.expected is not None)
        offline_validations.append({
            "invariant_id": inv.id,
            "description": inv.description,
            "syntactically_valid": is_valid,
            "formalization_proposal": f"assert_invariant_{inv.id}(state)"
        })

    api_key = get_settings().groq_api_key or os.getenv("GROQ_API_KEY")
    duration = time.perf_counter() - t0

    if not api_key:
        return MethodResult(
            method="t3-l",
            status=VerificationStatus.PROVIDER_UNAVAILABLE,
            duration_s=duration,
            fault_count=0,
            details={
                "provider_configured": False,
                "verification_performed": False,
                "provider_required": "Groq Cloud API",
                "message": (
                    "LLM provider is not configured. Set GROQ_API_KEY to enable live "
                    "formalization generation. Offline contract properties validated successfully."
                ),
                "offline_validation": {
                    "total_properties": len(offline_validations),
                    "valid_properties": sum(1 for v in offline_validations if v["syntactically_valid"]),
                    "properties": offline_validations
                },
                "formalization_proposals": [v["formalization_proposal"] for v in offline_validations],
                "candidate_version": version
            }
        )

    # Live LLM formalization is not implemented. Report that honestly instead of a pass:
    # T3-L only validates contract syntax and lists proposals, it never checks the candidate.
    return MethodResult(
        method="t3-l",
        status=VerificationStatus.UNSUPPORTED,
        duration_s=duration,
        fault_count=0,
        details={
            "provider_configured": True,
            "model": get_settings().llm_model,
            "verification_performed": False,
            "message": (
                "Live LLM formalization is not implemented. Contract properties were validated "
                "offline; no verification of the candidate was performed by T3-L."
            ),
            "offline_validation": {
                "total_properties": len(offline_validations),
                "valid_properties": sum(1 for v in offline_validations if v["syntactically_valid"]),
                "properties": offline_validations
            },
            "formalization_proposals": [v["formalization_proposal"] for v in offline_validations],
            "candidate_version": version
        }
    )
