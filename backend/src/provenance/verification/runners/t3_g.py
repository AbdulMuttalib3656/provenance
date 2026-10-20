from __future__ import annotations
import importlib.util
import time
from pathlib import Path
from ...config import ROOT_DIR
from .base import MethodResult, MethodFinding, VerificationStatus

def run_t3_g_verification(project_id: str, version: str = "1", timeout_s: int = 30) -> MethodResult:
    t0 = time.perf_counter()
    from ...core.projects import get_project_dir
    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        return MethodResult(
            method="t3-g",
            status=VerificationStatus.ERROR,
            error_message=f"Project directory '{project_id}' does not exist",
            duration_s=0.0
        )

    model_path = p_dir / "verification" / "smt_model.py"
    if not model_path.is_file():
        return MethodResult(
            method="t3-g",
            status=VerificationStatus.UNSUPPORTED,
            duration_s=time.perf_counter() - t0,
            details={"message": f"T3-G Bounded SMT Verification is unsupported for project '{project_id}': no SMT model found at {model_path}. Use Preparation Workspace to synthesize a Z3 transition model."}
        )

    try:
        spec = importlib.util.spec_from_file_location("smt_model", str(model_path))
        if not spec or not spec.loader:
            raise ImportError(f"Cannot load SMT model spec from {model_path}")
        smt_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(smt_mod)

        bound_steps = 6
        timeout_ms = int(timeout_s * 1000)

        if hasattr(smt_mod, "verify_order_service_smt"):
            res = smt_mod.verify_order_service_smt(version=str(version), max_steps=bound_steps, timeout_ms=timeout_ms)
        elif hasattr(smt_mod, "verify_bounded_smt"):
            res = smt_mod.verify_bounded_smt(version=str(version), max_steps=bound_steps, timeout_ms=timeout_ms)
        else:
            return MethodResult(
                method="t3-g",
                status=VerificationStatus.UNSUPPORTED,
                error_message="SMT model file does not expose standard verification entry point (verify_order_service_smt or verify_bounded_smt).",
                duration_s=time.perf_counter() - t0
            )

        duration = time.perf_counter() - t0
        solver_status = res.get("solver_status")

        findings = []
        if solver_status == "sat":
            status = VerificationStatus.FAILED
            findings.append(MethodFinding(
                property_id=res.get("violating_invariant", "contract_invariant_violation"),
                description=f"SMT solver found a reachable state violating contract invariant within {bound_steps} steps",
                counterexample=res.get("counterexample"),
                severity="violation"
            ))
        elif solver_status == "unsat":
            status = VerificationStatus.PASSED
        else:
            status = VerificationStatus.INCONCLUSIVE

        return MethodResult(
            method="t3-g",
            status=status,
            duration_s=duration,
            fault_count=len(findings),
            findings=findings,
            details={
                "solver": "Z3 Theorem Prover",
                "solver_status": solver_status,
                "bounds": res.get("bounds", {"max_sequence_length": bound_steps}),
                "model_correspondence": (
                    "Direct behavioral encoding of discrete state machine transitions "
                    f"corresponding to candidate Version {version} logic."
                ),
                "soundness_scope": (
                    f"Bounded proof: verifies absence of invariant violations up to {bound_steps} transitions. "
                    "Does not guarantee absence of violations in deeper sequences or unbounded state spaces."
                ),
                "candidate_version": version
            }
        )

    except Exception as e:
        return MethodResult(
            method="t3-g",
            status=VerificationStatus.ERROR,
            error_message=f"T3-G execution failed: {type(e).__name__}: {e}",
            duration_s=time.perf_counter() - t0
        )
