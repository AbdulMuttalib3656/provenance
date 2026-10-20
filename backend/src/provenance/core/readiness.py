from __future__ import annotations
import os
import json
from enum import Enum
from pathlib import Path
from typing import Any
from ..config import get_settings
from .projects import get_project_dir, DEMO_PROJECTS
from .analyzer import analyze_project

class ReadinessState(str, Enum):
    READY = "READY"
    REQUIRES_PREPARATION = "REQUIRES_PREPARATION"
    REQUIRES_USER_INPUT = "REQUIRES_USER_INPUT"
    BLOCKED = "BLOCKED"
    UNSUPPORTED = "UNSUPPORTED"
    PREPARATION_FAILED = "PREPARATION_FAILED"

class ArtifactLifecycle(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    GENERATED = "GENERATED"
    STRUCTURALLY_VALIDATED = "STRUCTURALLY_VALIDATED"
    REVIEWED_APPROVED = "REVIEWED_APPROVED"
    READY_FOR_EXECUTION = "READY_FOR_EXECUTION"
    EXECUTED = "EXECUTED"
    RESULT_INTERPRETED = "RESULT_INTERPRETED"

def get_preparation_meta_path(project_id: str) -> Path | None:
    p_dir = get_project_dir(project_id)
    if not p_dir:
        return None
    return p_dir / ".provenance_prep.json"

def load_preparation_meta(project_id: str) -> dict[str, Any]:
    meta_p = get_preparation_meta_path(project_id)
    if meta_p and meta_p.is_file():
        try:
            return json.loads(meta_p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_preparation_meta(project_id: str, data: dict[str, Any]) -> None:
    meta_p = get_preparation_meta_path(project_id)
    if meta_p:
        meta_p.write_text(json.dumps(data, indent=2), encoding="utf-8")

def assess_readiness(project_id: str) -> dict[str, Any]:
    analysis = analyze_project(project_id)
    prep_meta = load_preparation_meta(project_id)
    p_dir = get_project_dir(project_id)

    has_provider = bool(get_settings().groq_api_key or os.getenv("GROQ_API_KEY"))
    exec_supported = analysis["capabilities"]["execution_supported"]

    methods_readiness = {}

    # --- T1: Conventional Testing ---
    t1_meta = prep_meta.get("t1", {})
    t1_lifecycle = t1_meta.get("lifecycle", ArtifactLifecycle.NOT_STARTED.value)
    
    if not exec_supported:
        methods_readiness["t1"] = {
            "state": ReadinessState.UNSUPPORTED.value,
            "lifecycle": t1_lifecycle,
            "reason": "Host isolated execution subsystem currently supports Python 3 runtimes.",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": "Switch to a supported runtime project or inspect statically.",
            "scope": "Syntactic and static analysis only.",
            "limitations": "Dynamic test execution unavailable for this runtime environment."
        }
    elif len(analysis["discovered_tests"]) > 0 or t1_lifecycle in (ArtifactLifecycle.REVIEWED_APPROVED.value, ArtifactLifecycle.READY_FOR_EXECUTION.value):
        methods_readiness["t1"] = {
            "state": ReadinessState.READY.value,
            "lifecycle": ArtifactLifecycle.READY_FOR_EXECUTION.value if t1_lifecycle == ArtifactLifecycle.NOT_STARTED.value else t1_lifecycle,
            "reason": f"Deterministic test suite ready ({len(analysis['discovered_tests'])} test file(s) discovered).",
            "can_prepare": False,
            "requires_user_approval": False,
            "next_action": "Execute T1 verification against candidate.",
            "scope": "Unit boundary checks and deterministic test cases.",
            "limitations": "Passing conventional tests proves absence of specified defects only; not universal correctness."
        }
    elif len(analysis["ambiguities"]) > 0 and not t1_meta.get("clarifications_resolved", False):
        methods_readiness["t1"] = {
            "state": ReadinessState.REQUIRES_USER_INPUT.value,
            "lifecycle": t1_lifecycle,
            "reason": "Specification ambiguity detected. User clarification required before synthesizing candidate tests.",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": "Review ambiguous boundary conditions and choose candidate interpretation.",
            "scope": "Pending requirement clarification.",
            "limitations": "Candidate test assertions cannot be invented without confirmed business expectations."
        }
    elif t1_lifecycle == ArtifactLifecycle.STRUCTURALLY_VALIDATED.value:
        methods_readiness["t1"] = {
            "state": ReadinessState.REQUIRES_USER_INPUT.value,
            "lifecycle": t1_lifecycle,
            "reason": "Synthesized candidate tests await user review and approval.",
            "can_prepare": False,
            "requires_user_approval": True,
            "next_action": "Inspect generated test assertions in Preparation Workspace and approve.",
            "scope": "Synthesized test suite.",
            "limitations": "Must be reviewed by developer before running against candidate."
        }
    else:
        methods_readiness["t1"] = {
            "state": ReadinessState.REQUIRES_PREPARATION.value,
            "lifecycle": t1_lifecycle,
            "reason": "No deterministic test suite found (e.g. tests/test_*.py).",
            "can_prepare": True,
            "requires_user_approval": True,
            "next_action": "Trigger automated T1 test synthesis from contracts/requirements in Preparation Workspace.",
            "scope": "Preparation of boundary assertions from specifications.",
            "limitations": "Requires candidate contract or function signatures."
        }

    # --- T2: Property-Based Testing ---
    t2_meta = prep_meta.get("t2", {})
    t2_lifecycle = t2_meta.get("lifecycle", ArtifactLifecycle.NOT_STARTED.value)
    has_t2 = analysis["has_t2_harness"] or (p_dir and (p_dir / "verification" / "hypothesis_harness.py").is_file())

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
    elif has_t2 or t2_lifecycle in (ArtifactLifecycle.REVIEWED_APPROVED.value, ArtifactLifecycle.READY_FOR_EXECUTION.value):
        methods_readiness["t2"] = {
            "state": ReadinessState.READY.value,
            "lifecycle": ArtifactLifecycle.READY_FOR_EXECUTION.value if t2_lifecycle == ArtifactLifecycle.NOT_STARTED.value else t2_lifecycle,
            "reason": "Hypothesis property harness and sequence strategies configured.",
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
    has_t3g = analysis["has_t3g_model"] or (p_dir and (p_dir / "verification" / "smt_model.py").is_file())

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
    elif has_t3g or t3g_lifecycle in (ArtifactLifecycle.REVIEWED_APPROVED.value, ArtifactLifecycle.READY_FOR_EXECUTION.value):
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
            "state": ReadinessState.READY.value,
            "lifecycle": ArtifactLifecycle.READY_FOR_EXECUTION.value,
            "reason": "Configured LLM provider ready for live contract proposal extraction.",
            "can_prepare": False,
            "requires_user_approval": True,
            "next_action": "Execute T3-L formalization proposal generation.",
            "scope": "Contract discovery, invariant extraction, and formalization proposals.",
            "limitations": "Model outputs remain proposals until structurally and semantically reviewed; AI correctness assertion is never proof."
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
        "methods": methods_readiness,
        "summary": {
            "ready_count": sum(1 for m in methods_readiness.values() if m["state"] == ReadinessState.READY.value),
            "requires_preparation_count": sum(1 for m in methods_readiness.values() if m["state"] == ReadinessState.REQUIRES_PREPARATION.value),
            "requires_user_input_count": sum(1 for m in methods_readiness.values() if m["state"] == ReadinessState.REQUIRES_USER_INPUT.value),
            "unsupported_count": sum(1 for m in methods_readiness.values() if m["state"] == ReadinessState.UNSUPPORTED.value)
        }
    }
