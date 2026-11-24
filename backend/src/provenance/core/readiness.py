from __future__ import annotations

import json
from enum import Enum
from typing import Any

from ..config import get_settings
from .analyzer import analyze_project, get_candidate_fingerprint
from .projects import get_project_dir


class ReadinessState(str, Enum):
    READY = "READY"
    REQUIRES_PREPARATION = "REQUIRES_PREPARATION"
    REQUIRES_USER_INPUT = "REQUIRES_USER_INPUT"
    BLOCKED = "BLOCKED"
    UNSUPPORTED = "UNSUPPORTED"
    PREPARATION_FAILED = "PREPARATION_FAILED"

class ArtifactLifecycle(str, Enum):
    NOT_STARTED = "not_started"
    GENERATED = "generated"
    STRUCTURALLY_VALIDATED = "structurally_validated"
    REVIEWED_APPROVED = "reviewed_approved"
    READY_FOR_EXECUTION = "ready_for_execution"
    EXECUTED = "executed"
    RESULT_INTERPRETED = "result_interpreted"

PREPARATION_FILE = ".provenance_prep.json"

_ON_DISK = ("reviewed_approved", "ready_for_execution")


def load_preparation_meta(project_id: str) -> dict[str, Any]:
    p_dir = get_project_dir(project_id)
    if not p_dir:
        return {}
    prep_file = p_dir / PREPARATION_FILE
    if prep_file.is_file():
        try:
            return json.loads(prep_file.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_preparation_meta(project_id: str, meta: dict[str, Any]) -> None:
    p_dir = get_project_dir(project_id)
    if not p_dir:
        return
    prep_file = p_dir / PREPARATION_FILE
    prep_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")

def assess_readiness(project_id: str, candidate_version: str = "1") -> dict[str, Any]:
    p_dir = get_project_dir(project_id)
    analysis = analyze_project(project_id)
    prep_meta = load_preparation_meta(project_id)
    settings = get_settings()

    curr_fingerprint = get_candidate_fingerprint(project_id, candidate_version)
    exec_supported = analysis.get("capabilities", {}).get("execution_supported", False)
    has_provider = bool(getattr(settings, "api_key_present", False) or getattr(settings, "groq_api_key", False) or getattr(settings, "gemini_api_key", False))

    methods_readiness: dict[str, dict[str, Any]] = {}

    # --- T1: Conventional Unit & Regression Testing ---
    t1_meta = prep_meta.get("t1", {})
    t1_lifecycle = t1_meta.get("lifecycle", ArtifactLifecycle.NOT_STARTED.value)
    discovered_tests = analysis.get("discovered_tests", [])
    has_discovered = len(discovered_tests) > 0

    t1_prepared_file = p_dir / "tests" / "test_prepared_invariants.py" if p_dir else None
    has_t1_prepared = t1_prepared_file.is_file() and t1_prepared_file.stat().st_size > 0 if t1_prepared_file else False

    t1_meta_fp = t1_meta.get("candidate_fingerprint")
    # Only an approved artifact (written to disk) can be stale; drafts never replace project files.
    is_t1_stale = bool(t1_meta_fp and t1_meta_fp != curr_fingerprint) and t1_lifecycle in _ON_DISK

    if not exec_supported:
        methods_readiness["t1"] = {
            "state": ReadinessState.UNSUPPORTED.value,
            "lifecycle": t1_lifecycle,
            "reason": "Execution environment not configured for this primary language.",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": "Configure isolated runtime in Settings.",
            "scope": "None",
            "limitations": "Non-Python execution not supported."
        }
    elif is_t1_stale:
        methods_readiness["t1"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": ArtifactLifecycle.NOT_STARTED.value,
            "reason": f"Prepared test suite belongs to a different candidate fingerprint ({t1_meta_fp} != {curr_fingerprint}). Re-preparation required.",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": f"Synthesize updated test suite for Candidate V{candidate_version}.",
            "scope": "Target candidate testing.",
            "limitations": "Stale artifacts cannot qualify for execution."
        }
    elif t1_lifecycle in (ArtifactLifecycle.REVIEWED_APPROVED.value, ArtifactLifecycle.READY_FOR_EXECUTION.value) and not has_t1_prepared and not has_discovered:
        methods_readiness["t1"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": ArtifactLifecycle.NOT_STARTED.value,
            "reason": "Approved test suite file is missing or empty in workspace. Re-synthesis required.",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": "Synthesize and approve conventional test suite.",
            "scope": "Preparation required.",
            "limitations": "Approval alone does not create files."
        }
    elif has_discovered or (has_t1_prepared and t1_lifecycle in (ArtifactLifecycle.REVIEWED_APPROVED.value, ArtifactLifecycle.READY_FOR_EXECUTION.value)):
        methods_readiness["t1"] = {
            "state": ReadinessState.READY.value,
            "lifecycle": ArtifactLifecycle.READY_FOR_EXECUTION.value if t1_lifecycle == ArtifactLifecycle.NOT_STARTED.value else t1_lifecycle,
            "reason": f"Discovered {len(discovered_tests)} test file(s) or approved test suite ready for execution.",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": f"Execute T1 verification suite against Candidate V{candidate_version}.",
            "scope": "Deterministic unit assertions within declared fixtures.",
            "limitations": "Assertions verify only explicitly tested execution paths."
        }
    elif analysis.get("ambiguities") and t1_lifecycle == ArtifactLifecycle.NOT_STARTED.value:
        methods_readiness["t1"] = {
            "state": ReadinessState.REQUIRES_USER_INPUT.value,
            "lifecycle": t1_lifecycle,
            "reason": "Ambiguities detected in project documentation or contracts that require user clarification before test synthesis.",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": "Provide clarification choices in Preparation Workspace to proceed with synthesis.",
            "scope": "Ambiguity resolution.",
            "limitations": "Synthesis paused pending developer clarification."
        }
    elif t1_lifecycle == ArtifactLifecycle.STRUCTURALLY_VALIDATED.value:
        methods_readiness["t1"] = {
            "state": ReadinessState.REQUIRES_USER_INPUT.value,
            "lifecycle": t1_lifecycle,
            "reason": "Synthesized test suite ready for developer review and approval.",
            "can_prepare": False,
            "requires_user_approval": True,
            "next_action": "Inspect synthesized assertions in Preparation Workspace and click Approve.",
            "scope": "Synthesized unit test suite.",
            "limitations": "Must be reviewed before execution."
        }
    else:
        methods_readiness["t1"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": t1_lifecycle,
            "reason": "No test suite (tests/test_*.py) discovered in workspace.",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": "Synthesize test suite in Preparation Workspace.",
            "scope": "Preparation of boundary assertions from specifications.",
            "limitations": "Requires candidate contract or function signatures."
        }

    # --- T2: Property-Based Testing ---
    t2_meta = prep_meta.get("t2", {})
    t2_lifecycle = t2_meta.get("lifecycle", ArtifactLifecycle.NOT_STARTED.value)
    t2_harness_file = p_dir / "verification" / "hypothesis_harness.py" if p_dir else None
    has_t2_file = t2_harness_file.is_file() and t2_harness_file.stat().st_size > 0 if t2_harness_file else False
    has_t2 = analysis.get("has_t2_harness", False) or has_t2_file

    t2_meta_fp = t2_meta.get("candidate_fingerprint")
    # Only an approved artifact (written to disk) can be stale; drafts never replace project files.
    is_t2_stale = bool(t2_meta_fp and t2_meta_fp != curr_fingerprint) and t2_lifecycle in _ON_DISK

    if not exec_supported:
        methods_readiness["t2"] = {
            "state": ReadinessState.UNSUPPORTED.value,
            "lifecycle": t2_lifecycle,
            "reason": "Hypothesis property-based fuzzing requires isolated Python runtime.",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": "Unsupported for this language.",
            "scope": "None",
            "limitations": "Dynamic property fuzzing not available."
        }
    elif is_t2_stale:
        methods_readiness["t2"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": ArtifactLifecycle.NOT_STARTED.value,
            "reason": f"Hypothesis harness belongs to a different candidate fingerprint ({t2_meta_fp} != {curr_fingerprint}). Re-preparation required.",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": f"Synthesize updated Hypothesis harness for Candidate V{candidate_version}.",
            "scope": "Candidate property fuzzing.",
            "limitations": "Stale property harness cannot qualify for execution."
        }
    elif t2_lifecycle in (ArtifactLifecycle.REVIEWED_APPROVED.value, ArtifactLifecycle.READY_FOR_EXECUTION.value) and not has_t2_file:
        methods_readiness["t2"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": ArtifactLifecycle.NOT_STARTED.value,
            "reason": "Approved Hypothesis harness file (verification/hypothesis_harness.py) is missing or empty. Re-synthesis required.",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": "Synthesize Hypothesis property harness in Preparation Workspace.",
            "scope": "Preparation required.",
            "limitations": "Approval alone does not create missing harness file."
        }
    elif has_t2_file or (has_t2 and t2_lifecycle in (ArtifactLifecycle.REVIEWED_APPROVED.value, ArtifactLifecycle.READY_FOR_EXECUTION.value)):
        methods_readiness["t2"] = {
            "state": ReadinessState.READY.value,
            "lifecycle": ArtifactLifecycle.READY_FOR_EXECUTION.value if t2_lifecycle == ArtifactLifecycle.NOT_STARTED.value else t2_lifecycle,
            "reason": "Hypothesis property harness and sequence strategies configured for execution.",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": "Execute T2 property fuzzing against candidate implementation.",
            "scope": "Stochastic property verification within bounded search budget (100 examples).",
            "limitations": "Passing finite property fuzzing does not guarantee universal correctness under all inputs."
        }
    elif t2_lifecycle == ArtifactLifecycle.STRUCTURALLY_VALIDATED.value:
        methods_readiness["t2"] = {
            "state": ReadinessState.REQUIRES_USER_INPUT.value,
            "lifecycle": t2_lifecycle,
            "reason": "Synthesized Hypothesis property harness ready for developer review.",
            "can_prepare": False,
            "requires_user_approval": True,
            "next_action": "Inspect Hypothesis generators in Preparation Workspace and approve.",
            "scope": "Synthesized state-machine properties.",
            "limitations": "Harness must directly invoke active candidate module."
        }
    else:
        methods_readiness["t2"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": t2_lifecycle,
            "reason": "Missing Hypothesis property harness (verification/hypothesis_harness.py).",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": "Prepare Hypothesis property harness in Preparation Workspace.",
            "scope": "Synthesis of invariants and input strategies.",
            "limitations": "Requires module interface contracts."
        }

    # --- T3-G: SMT-Based Bounded Verification ---
    t3g_meta = prep_meta.get("t3-g", {})
    t3g_lifecycle = t3g_meta.get("lifecycle", ArtifactLifecycle.NOT_STARTED.value)
    smt_file = p_dir / "verification" / "smt_model.py" if p_dir else None
    has_smt_file = smt_file.is_file() and smt_file.stat().st_size > 0 if smt_file else False
    has_t3g = analysis.get("has_t3g_model", False) or has_smt_file

    t3g_meta_fp = t3g_meta.get("candidate_fingerprint")
    is_t3g_stale = bool(t3g_meta_fp and t3g_meta_fp != curr_fingerprint)

    if not exec_supported:
        methods_readiness["t3-g"] = {
            "state": ReadinessState.UNSUPPORTED.value,
            "lifecycle": t3g_lifecycle,
            "reason": "Z3 Python SMT solver requires Python execution environment.",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": "Unsupported for non-Python projects.",
            "scope": "None",
            "limitations": "Z3 bounded SMT solver unavailable."
        }
    elif is_t3g_stale:
        methods_readiness["t3-g"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": ArtifactLifecycle.NOT_STARTED.value,
            "reason": f"SMT model belongs to a different candidate fingerprint ({t3g_meta_fp} != {curr_fingerprint}). Re-preparation required.",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": f"Synthesize updated SMT model for Candidate V{candidate_version}.",
            "scope": "Bounded SMT verification.",
            "limitations": "Stale SMT model cannot qualify for execution."
        }
    elif t3g_lifecycle in (ArtifactLifecycle.REVIEWED_APPROVED.value, ArtifactLifecycle.READY_FOR_EXECUTION.value) and not has_smt_file:
        methods_readiness["t3-g"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": ArtifactLifecycle.NOT_STARTED.value,
            "reason": "Approved SMT model file (verification/smt_model.py) is missing or empty. Re-synthesis required.",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": "Prepare Z3 transition relation model in Preparation Workspace.",
            "scope": "Preparation required.",
            "limitations": "Approval alone does not create missing SMT file."
        }
    elif has_smt_file or (has_t3g and t3g_lifecycle in (ArtifactLifecycle.REVIEWED_APPROVED.value, ArtifactLifecycle.READY_FOR_EXECUTION.value)):
        methods_readiness["t3-g"] = {
            "state": ReadinessState.READY.value,
            "lifecycle": ArtifactLifecycle.READY_FOR_EXECUTION.value if t3g_lifecycle == ArtifactLifecycle.NOT_STARTED.value else t3g_lifecycle,
            "reason": "Discrete Z3 SMT transition model configured with explicit bounded horizon (K=6).",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": "Execute T3-G bounded SMT solver verification.",
            "scope": "Exhaustive bounded verification within K=6 transition steps.",
            "limitations": "Bounded UNSAT proves absence of violations only within the encoded search space and step horizon; does not prove arbitrary unbounded correctness."
        }
    elif t3g_lifecycle == ArtifactLifecycle.STRUCTURALLY_VALIDATED.value:
        methods_readiness["t3-g"] = {
            "state": ReadinessState.REQUIRES_USER_INPUT.value,
            "lifecycle": t3g_lifecycle,
            "reason": "Synthesized Z3 state transition model ready for review.",
            "can_prepare": False,
            "requires_user_approval": True,
            "next_action": "Inspect Z3 state variables and transition constraints in Preparation Workspace.",
            "scope": "Synthesized state-space model.",
            "limitations": "Model/source correspondence must be validated."
        }
    else:
        methods_readiness["t3-g"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": t3g_lifecycle,
            "reason": "Missing discrete SMT model (verification/smt_model.py).",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": "Prepare Z3 transition relation model in Preparation Workspace.",
            "scope": "Formalization of discrete state variables and invariants.",
            "limitations": "Requires known state machine transitions."
        }

    # --- T3-L: LLM-Assisted Formalization ---
    t3l_meta = prep_meta.get("t3-l", {})
    t3l_lifecycle = t3l_meta.get("lifecycle", ArtifactLifecycle.NOT_STARTED.value)

    if has_provider:
        methods_readiness["t3-l"] = {
            "state": ReadinessState.UNSUPPORTED.value,
            "lifecycle": t3l_lifecycle,
            "reason": "Provider key found, but live LLM formalization is not implemented. T3-L only checks contract syntax and never verifies the candidate.",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": "Use T1, T2 or T3-G for verification. The key is still used for repair suggestions.",
            "scope": "Offline contract syntax check and proposal list.",
            "limitations": "Produces no verification result."
        }
    else:
        methods_readiness["t3-l"] = {
            "state": ReadinessState.REQUIRES_USER_INPUT.value,
            "lifecycle": t3l_lifecycle,
            "reason": "External LLM provider not configured. Local deterministic methods remain fully operational.",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": "Configure API Key in Settings to enable live LLM formalization, or use offline contracts.",
            "scope": "Offline structural validation only.",
            "limitations": "Live LLM formalization generation disabled without provider key."
        }

    return {
        "project_id": project_id,
        "candidate_version": candidate_version,
        "candidate_fingerprint": curr_fingerprint,
        "methods": methods_readiness,
        "summary": {
            "ready_count": sum(1 for m in methods_readiness.values() if m["state"] == ReadinessState.READY.value),
            "requires_preparation_count": sum(1 for m in methods_readiness.values() if m["state"] == ReadinessState.REQUIRES_PREPARATION.value),
            "requires_user_input_count": sum(1 for m in methods_readiness.values() if m["state"] == ReadinessState.REQUIRES_USER_INPUT.value),
            "unsupported_count": sum(1 for m in methods_readiness.values() if m["state"] == ReadinessState.UNSUPPORTED.value)
        }
    }
