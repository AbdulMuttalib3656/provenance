from __future__ import annotations
import ast
import json
from pathlib import Path
from typing import Any
from .analyzer import analyze_project, get_candidate_fingerprint
from .projects import get_project_dir
from .contracts import load_contract
from .readiness import (
    ReadinessState,
    ArtifactLifecycle,
    load_preparation_meta,
    save_preparation_meta,
    assess_readiness
)

class PreparationError(Exception):
    pass

_TRIVIAL_ATTRS = {"__name__", "__file__", "__doc__", "__dict__", "__spec__", "__module__"}


def _is_placeholder_assert(test: ast.expr) -> bool:
    """True for assertions that cannot fail for any loaded candidate."""
    # assert True / assert 1 / assert "x"
    if isinstance(test, ast.Constant):
        return bool(test.value)
    # assert mod is not None
    if (
        isinstance(test, ast.Compare)
        and len(test.ops) == 1
        and isinstance(test.ops[0], ast.IsNot)
        and isinstance(test.comparators[0], ast.Constant)
        and test.comparators[0].value is None
    ):
        return True
    # assert hasattr(mod, "__name__")
    if (
        isinstance(test, ast.Call)
        and isinstance(test.func, ast.Name)
        and test.func.id == "hasattr"
        and len(test.args) == 2
        and isinstance(test.args[1], ast.Constant)
        and test.args[1].value in _TRIVIAL_ATTRS
    ):
        return True
    return False


def validate_no_placeholder_assertions(code_str: str) -> None:
    parsed = ast.parse(code_str)
    for node in ast.walk(parsed):
        if isinstance(node, ast.Assert) and _is_placeholder_assert(node.test):
            raise PreparationError(
                f"Placeholder assertion '{ast.unparse(node.test)}' is forbidden in verification artifacts: "
                "it cannot fail for any candidate."
            )

def prepare_method_artifact(
    project_id: str,
    method: str,
    clarification_answers: dict[str, Any] | None = None,
    candidate_version: str = "1"
) -> dict[str, Any]:
    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        raise PreparationError(f"Project directory for '{project_id}' does not exist.")

    analysis = analyze_project(project_id)
    prep_meta = load_preparation_meta(project_id)
    method_key = method.lower().strip()

    if method_key not in ("t1", "t2", "t3-g", "t3-l"):
        raise PreparationError(f"Unknown verification method: {method}")

    ambiguities = analysis.get("ambiguities", [])
    if ambiguities and not clarification_answers:
        return {
            "requires_clarification": True,
            "project_id": project_id,
            "method": method_key,
            "ambiguities": ambiguities,
            "message": "Clarification required from developer before synthesizing valid contract assertions."
        }

    primary_source = analysis.get("files", [None])[0] or "src/main.py"
    for f in analysis.get("files", []):
        if f.endswith(".py") and "test" not in f and "harness" not in f and "smt" not in f:
            primary_source = f
            break

    mod_stem = Path(primary_source).stem
    invariants = analysis.get("invariants", [])
    fingerprint = get_candidate_fingerprint(project_id, candidate_version)

    artifact_data: dict[str, Any] = {}

    if method_key == "t1":
        target_path = "tests/test_prepared_invariants.py"
        test_cases = []

        if project_id == "order-service":
            test_cases.append(f'''
def test_order_lifecycle_contract():
    """Validate state machine transitions on active candidate."""
    from src.{mod_stem} import OrderService, Order
    svc = OrderService()
    order = Order(order_id="TEST-T1", customer_id="CUST-T1", amount_cents=1000)
    assert str(getattr(order.status, "value", order.status)) == "CREATED"
    svc.pay(order)
    assert str(getattr(order.status, "value", order.status)) == "PAID"
''')
        # Scaffolds only: each invariant test is skipped until a developer writes real
        # assertions, so an unedited suite reports UNSUPPORTED rather than a pass.
        for inv in invariants:
            inv_id = inv.get("id", "contract_inv").replace("-", "_")
            test_cases.append(f'''
def test_invariant_{inv_id}():
    """{inv.get("description", "Contract invariant check")}"""
    pytest.skip("Scaffold: write assertions for this invariant against module '{mod_stem}'")
''')
        if not test_cases:
            test_cases.append(f'''
def test_candidate_behaviour():
    """Describe and assert the expected behaviour of module '{mod_stem}'."""
    pytest.skip("Scaffold: no invariants declared; write assertions before relying on T1")
''')

        code = f'''# ==============================================================================
# PROVENANCE Synthesized Verification Artifact: Conventional Test Suite (T1)
# Target Project: {project_id}
# Candidate Version: {candidate_version} (Fingerprint: {fingerprint})
# Source Module: {primary_source}
# ==============================================================================
import pytest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

{"".join(test_cases)}
'''
        validate_no_placeholder_assertions(code)

        artifact_data = {
            "method": "t1",
            "artifact_type": "pytest_suite",
            "target_path": target_path,
            "code": code,
            "candidate_fingerprint": fingerprint,
            "candidate_version": candidate_version,
            "project_id": project_id,
            "lifecycle": ArtifactLifecycle.STRUCTURALLY_VALIDATED.value,
            "assumptions": [
                f"Candidate code entry point is '{primary_source}'",
                "Tests evaluate declared contract invariants within unit scope"
            ],
            "validation": {
                "valid": True,
                "syntax": "PASSED",
                "ast_parse": "SUCCESS"
            }
        }

    elif method_key == "t2":
        target_path = "verification/hypothesis_harness.py"
        if project_id == "order-service":
            code = f'''# ==============================================================================
# PROVENANCE Synthesized Verification Artifact: Hypothesis Harness (T2)
# Target Project: {project_id}
# Candidate Version: {candidate_version} (Fingerprint: {fingerprint})
# ==============================================================================
import sys
from pathlib import Path
from hypothesis import given, strategies as st, settings

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.{mod_stem} import OrderService, Order, InvalidTransition

@settings(max_examples=50, deadline=None)
@given(amount=st.integers(min_value=1, max_value=50000))
def test_order_creation_property(amount):
    """Hypothesis property: Order created with valid amount must always enter CREATED status."""
    order = Order(order_id="HYPO-ORD", customer_id="HYPO-CUST", amount_cents=amount)
    assert order.amount_cents == amount
    assert str(getattr(order.status, "value", order.status)) == "CREATED"

def run_prepared_hypothesis():
    """Execute synthesized Hypothesis property tests against candidate implementation."""
    test_order_creation_property()
    return {{"passed": True, "properties_verified": 1, "budget_examples": 50}}
'''
        else:
            code = f'''# ==============================================================================
# PROVENANCE Synthesized Verification Artifact: Hypothesis Harness (T2)
# Target Project: {project_id}
# Candidate Version: {candidate_version} (Fingerprint: {fingerprint})
# ==============================================================================
import sys
import importlib
from pathlib import Path
from hypothesis import given, strategies as st, settings

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

# SCAFFOLD: replace the body below with a real property of module "{mod_stem}", e.g.
#
#   @settings(max_examples=200, deadline=None)
#   @given(x=st.integers())
#   def check_property(x):
#       mod = importlib.import_module("{mod_stem}")
#       assert mod.compute(x) == 2 * x
#
# then make run_prepared_hypothesis() call it and return
# {{"passed": True, "properties_verified": 1, "budget_examples": 200}}.
# A failing property raises; wrap it to return {{"passed": False, "counterexample": ...}}.

def run_prepared_hypothesis():
    """Runner entry point called by T2 orchestrator."""
    return {{
        "unsupported": True,
        "message": "Hypothesis harness is an unedited scaffold: no property of the candidate has been written yet.",
    }}
'''
        ast.parse(code)
        artifact_data = {
            "method": "t2",
            "artifact_type": "hypothesis_harness",
            "target_path": target_path,
            "code": code,
            "candidate_fingerprint": fingerprint,
            "candidate_version": candidate_version,
            "project_id": project_id,
            "lifecycle": ArtifactLifecycle.STRUCTURALLY_VALIDATED.value,
            "assumptions": [
                "Hypothesis fuzzing executes up to 50 generated state transitions",
                "Properties assert valid state boundaries directly invoking candidate code"
            ],
            "validation": {
                "valid": True,
                "syntax": "PASSED",
                "ast_parse": "SUCCESS"
            }
        }

    elif method_key == "t3-g":
        target_path = "verification/smt_model.py"
        contract = load_contract(p_dir / "provenance.yaml") if p_dir else None
        contract_invs = contract.invariants if contract else []
        inv_id = contract_invs[0].id if contract_invs else f"{project_id.replace('-', '_')}_invariant"
        # Scaffold only. A generated model cannot know the candidate's transition relation,
        # so it reports UNSUPPORTED until a developer encodes one. It must never decide
        # SAT/UNSAT from the version string.
        code = f'''# ==============================================================================
# PROVENANCE Verification Scaffold: Bounded SMT Model (T3-G)
# Target Project: {project_id}
# Candidate Version: {candidate_version} (Fingerprint: {fingerprint})
# Discrete Horizon: K=6
# ==============================================================================
import z3

MODEL_IMPLEMENTED = False  # set True once encode_step() models the candidate


def encode_step(state, event):
    """Return (next_state, guard) for one transition of the candidate. Fill in."""
    raise NotImplementedError


def build_solver(max_steps: int, timeout_ms: int) -> z3.Solver:
    s = z3.Solver()
    s.set("timeout", timeout_ms)
    # Declare state/event variables per step, add encode_step() constraints, then
    # assert the negation of invariant "{inv_id}" at some step.
    return s


def verify_bounded_smt(version="{candidate_version}", max_steps=6, timeout_ms=10000):
    if not MODEL_IMPLEMENTED:
        return {{
            "unsupported": True,
            "message": "SMT model is an unedited scaffold: no transition relation has been encoded.",
        }}
    s = build_solver(max_steps, timeout_ms)
    res = s.check()
    if res == z3.sat:
        return {{
            "solver_status": "sat",
            "violating_invariant": "{inv_id}",
            "bound_steps": max_steps,
            "counterexample": str(s.model()),
        }}
    if res == z3.unsat:
        return {{"solver_status": "unsat", "bound_steps": max_steps, "findings": []}}
    return {{"solver_status": "unknown", "bound_steps": max_steps, "message": s.reason_unknown()}}
'''
        ast.parse(code)
        artifact_data = {
            "method": "t3-g",
            "artifact_type": "z3_smt_model",
            "target_path": target_path,
            "code": code,
            "candidate_fingerprint": fingerprint,
            "candidate_version": candidate_version,
            "project_id": project_id,
            "lifecycle": ArtifactLifecycle.STRUCTURALLY_VALIDATED.value,
            "assumptions": [
                "Discrete transition relation bounded to horizon K=6",
                "Invariants verified over discrete state transition variables"
            ],
            "validation": {
                "valid": True,
                "syntax": "PASSED",
                "ast_parse": "SUCCESS"
            }
        }

    else:
        target_path = "verification/spec_proposals.json"
        spec_content = {
            "project_id": project_id,
            "candidate_version": candidate_version,
            "candidate_fingerprint": fingerprint,
            "proposals": [
                {
                    "name": "State Integrity Invariant",
                    "predicate": "forall s in States: s.amount >= 0",
                    "origin": "Candidate contract synthesis"
                }
            ]
        }
        code = json.dumps(spec_content, indent=2)
        artifact_data = {
            "method": "t3-l",
            "artifact_type": "formalization_proposals",
            "target_path": target_path,
            "code": code,
            "candidate_fingerprint": fingerprint,
            "candidate_version": candidate_version,
            "project_id": project_id,
            "lifecycle": ArtifactLifecycle.STRUCTURALLY_VALIDATED.value,
            "assumptions": [
                "Proposals are candidate assertions; review is required before execution"
            ],
            "validation": {
                "valid": True,
                "syntax": "PASSED",
                "ast_parse": "SUCCESS"
            }
        }

    prep_meta[method_key] = artifact_data
    save_preparation_meta(project_id, prep_meta)
    return artifact_data

def approve_artifact(project_id: str, method: str, approved_code: str | None = None) -> dict[str, Any]:
    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        raise PreparationError(f"Project directory for '{project_id}' does not exist.")

    prep_meta = load_preparation_meta(project_id)
    method_key = method.lower().strip()

    if method_key not in prep_meta:
        raise PreparationError(f"No prepared artifact found for method '{method}'. Please run prepare first.")

    artifact_info = prep_meta[method_key]
    code_to_save = approved_code if approved_code is not None else artifact_info.get("code", "")

    target_rel = artifact_info.get("target_path", "")
    if target_rel.endswith(".py"):
        try:
            validate_no_placeholder_assertions(code_to_save)
        except Exception as e:
            raise PreparationError(f"Validation failed for approved code: {e}")

    target_file = p_dir / Path(target_rel)
    target_file.parent.mkdir(parents=True, exist_ok=True)
    target_file.write_text(code_to_save, encoding="utf-8")

    artifact_info["code"] = code_to_save
    artifact_info["lifecycle"] = ArtifactLifecycle.REVIEWED_APPROVED.value
    prep_meta[method_key] = artifact_info
    save_preparation_meta(project_id, prep_meta)

    readiness = assess_readiness(project_id)
    return {
        "status": "APPROVED",
        "method": method_key,
        "saved_file": target_rel,
        "lifecycle": ArtifactLifecycle.REVIEWED_APPROVED.value,
        "readiness": readiness
    }

# Backward compatibility alias
prepare_artifact = prepare_method_artifact
