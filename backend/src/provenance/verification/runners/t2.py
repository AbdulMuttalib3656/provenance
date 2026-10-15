from __future__ import annotations
import importlib.util
import sys
import time
from pathlib import Path
from ...config import ROOT_DIR
from .base import MethodResult, MethodFinding, VerificationStatus

def run_t2_verification(project_id: str, version: str = "1", timeout_s: int = 30) -> MethodResult:
    t0 = time.perf_counter()
    from ...core.projects import get_project_dir
    p_dir = get_project_dir(project_id)
    if not p_dir.is_dir():
        return MethodResult(
            method="t2",
            status=VerificationStatus.ERROR,
            error_message=f"Project directory '{project_id}' does not exist",
            duration_s=0.0
        )

    # Currently, T2 property testing is specifically configured for order-service
    if project_id != "order-service":
        return MethodResult(
            method="t2",
            status=VerificationStatus.UNSUPPORTED,
            duration_s=time.perf_counter() - t0,
            details={"message": f"T2 Property-Based Testing is unsupported for project '{project_id}'"}
        )

    harness_path = p_dir / "verification" / "hypothesis_harness.py"
    if not harness_path.is_file():
        return MethodResult(
            method="t2",
            status=VerificationStatus.UNSUPPORTED,
            duration_s=time.perf_counter() - t0,
            details={"message": f"No Hypothesis harness found at {harness_path}"}
        )

    # Resolve candidate module
    candidate_mod_name = "order_service_v2" if str(version) in ("2", "v2") else "order_service"
    candidate_path = p_dir / "src" / f"{candidate_mod_name}.py"
    if not candidate_path.is_file():
        return MethodResult(
            method="t2",
            status=VerificationStatus.ERROR,
            error_message=f"Candidate module file '{candidate_path}' not found",
            duration_s=time.perf_counter() - t0
        )

    try:
        # Dynamically import candidate classes
        spec_c = importlib.util.spec_from_file_location(candidate_mod_name, str(candidate_path))
        if not spec_c or not spec_c.loader:
            raise ImportError(f"Cannot load candidate spec from {candidate_path}")
        candidate_mod = importlib.util.module_from_spec(spec_c)
        sys.modules[candidate_mod_name] = candidate_mod
        spec_c.loader.exec_module(candidate_mod)

        # Import harness
        spec_h = importlib.util.spec_from_file_location("hypothesis_harness", str(harness_path))
        if not spec_h or not spec_h.loader:
            raise ImportError(f"Cannot load harness spec from {harness_path}")
        harness_mod = importlib.util.module_from_spec(spec_h)
        sys.modules["hypothesis_harness"] = harness_mod
        spec_h.loader.exec_module(harness_mod)

        # Run Hypothesis tests against candidate classes
        res = harness_mod.run_order_service_hypothesis(
            service_cls=candidate_mod.OrderService,
            order_cls=candidate_mod.Order,
            invalid_transition_exc=candidate_mod.InvalidTransition,
            budget=25
        )

        duration = time.perf_counter() - t0
        findings = []
        for viol in res.get("violations", []):
            findings.append(MethodFinding(
                property_id=viol.get("property", "unknown_property"),
                description=viol.get("description", "Invariant violated under Hypothesis testing"),
                counterexample=viol.get("shrunk_example", {}).get("sequence", []),
                severity="violation"
            ))

        status = VerificationStatus.PASSED if not findings else VerificationStatus.FAILED

        return MethodResult(
            method="t2",
            status=status,
            duration_s=duration,
            fault_count=len(findings),
            findings=findings,
            details={
                "generated_cases": res.get("generated_cases", 0),
                "candidate_version": version,
                "strategy": "Hypothesis arbitrary sequence exploration with shrinking"
            }
        )

    except Exception as e:
        return MethodResult(
            method="t2",
            status=VerificationStatus.ERROR,
            error_message=f"T2 execution failed: {type(e).__name__}: {e}",
            duration_s=time.perf_counter() - t0
        )
