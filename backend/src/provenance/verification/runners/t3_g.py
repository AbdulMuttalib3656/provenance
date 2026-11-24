from __future__ import annotations
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from ...config import ROOT_DIR
from ...security.sandbox import run_isolated_command
from .base import (
    MethodResult,
    MethodFinding,
    VerificationStatus,
    WORKER_MARKER_PROLOGUE,
    extract_marked_result,
    new_result_marker,
)

def run_t3_g_verification(project_id: str, version: str = "1", timeout_s: int = 30) -> MethodResult:
    """T3-G SMT Bounded Invariant Proof Runner.
    
    Encodes discrete transition relations into Z3 logic up to step horizon K=6.
    Distinguishes bounded model-level safety proofs from source-to-model correspondence,
    and guarantees that only valid countermodels produce FAILED and bounded UNSAT produces PASSED.
    """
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

    worker_script = WORKER_MARKER_PROLOGUE + """
import sys, json
from pathlib import Path
import importlib.util

project_id = sys.argv[1]
p_dir = Path(sys.argv[2]).resolve()
version = sys.argv[3]
timeout_s = float(sys.argv[4])
model_path = Path(sys.argv[5]).resolve()

if str(p_dir) not in sys.path:
    sys.path.insert(0, str(p_dir))
if str(p_dir / "src") not in sys.path:
    sys.path.insert(0, str(p_dir / "src"))

try:
    spec = importlib.util.spec_from_file_location("smt_model", str(model_path))
    smt_mod = importlib.util.module_from_spec(spec)
    sys.modules["smt_model"] = smt_mod
    spec.loader.exec_module(smt_mod)

    bound_steps = 6
    timeout_ms = int(timeout_s * 1000)

    if hasattr(smt_mod, "verify_order_service_smt"):
        res = smt_mod.verify_order_service_smt(version=str(version), max_steps=bound_steps, timeout_ms=timeout_ms)
    elif hasattr(smt_mod, "verify_bounded_smt"):
        res = smt_mod.verify_bounded_smt(version=str(version), max_steps=bound_steps, timeout_ms=timeout_ms)
    else:
        res = {"unsupported": True, "message": "SMT model does not expose standard verification entry point (verify_order_service_smt or verify_bounded_smt)."}

    # NEVER use project_id to establish source-to-model correspondence!
    # Correspondence must be explicitly claimed by the model and verified by evidence.
    source_claimed = bool(getattr(smt_mod, "SOURCE_VERIFICATION_CLAIMED", False)) and bool(res.get("source_verification_claimed", False))
    res["source_verification_claimed"] = source_claimed

    print(_RESULT_MARKER + json.dumps(res, default=str))
except Exception as e:
    import traceback
    print("PROVENANCE_ERROR:" + str(e)); traceback.print_exc()
    sys.exit(1)
"""

    # Keep the solver budget below the process watchdog so Z3 can return 'unknown'
    # and the worker can report it, instead of being killed mid-solve.
    solver_timeout_s = max(1.0, timeout_s * 0.75)
    marker = new_result_marker()
    marker_fd, marker_path = tempfile.mkstemp(prefix="provenance-marker-")
    with os.fdopen(marker_fd, "w", encoding="utf-8") as fh:
        fh.write(marker)

    try:
        proc = run_isolated_command(
            [sys.executable, "-c", worker_script, project_id, str(p_dir), str(version), str(solver_timeout_s), str(model_path), marker_path],
            cwd=str(p_dir),
            timeout_s=timeout_s,
            extra_env={
                "PROVENANCE_CANDIDATE_VERSION": str(version),
                "PYTHONPATH": os.pathsep.join([str(p_dir), str(p_dir / "src"), str(ROOT_DIR / "backend" / "src")] + ([os.environ["PYTHONPATH"]] if "PYTHONPATH" in os.environ else []))
            }
        )

        duration = time.perf_counter() - t0

        if proc.returncode != 0:
            err = proc.stderr or proc.stdout
            if "PROVENANCE_ERROR:" in err:
                err = err.split("PROVENANCE_ERROR:")[1].strip()
            return MethodResult(
                method="t3-g",
                status=VerificationStatus.ERROR,
                error_message=f"T3-G worker execution failed: {err[:300]}",
                duration_s=duration
            )

        res_json = extract_marked_result(proc.stdout, marker)
        if res_json is None:
            return MethodResult(
                method="t3-g",
                status=VerificationStatus.ERROR,
                error_message="T3-G worker exited without producing result payload.",
                duration_s=duration
            )

        try:
            res = json.loads(res_json)
        except json.JSONDecodeError as jde:
            return MethodResult(
                method="t3-g",
                status=VerificationStatus.ERROR,
                error_message=f"Malformed JSON in T3-G solver payload: {jde}",
                duration_s=duration
            )

        if not isinstance(res, dict) or not res:
            return MethodResult(
                method="t3-g",
                status=VerificationStatus.ERROR,
                error_message="T3-G worker returned an empty or invalid dictionary payload.",
                duration_s=duration
            )

        if res.get("unsupported"):
            return MethodResult(
                method="t3-g",
                status=VerificationStatus.UNSUPPORTED,
                error_message=res.get("message", "SMT model unsupported"),
                duration_s=duration
            )

        solver_status = res.get("solver_status")
        if not solver_status or solver_status not in ("sat", "unsat", "unknown"):
            return MethodResult(
                method="t3-g",
                status=VerificationStatus.ERROR,
                error_message=f"Malformed or missing solver_status in T3-G result: '{solver_status}'",
                duration_s=duration
            )

        bound_steps = res.get("bound_steps", 6)
        source_claimed = bool(res.get("source_verification_claimed", False))
        findings: list[MethodFinding] = []

        if solver_status == "sat":
            # SAT may produce FAILED only when a valid countermodel or violation result is available
            raw_findings = res.get("findings")
            if raw_findings and isinstance(raw_findings, list):
                for f in raw_findings:
                    cex = f.get("counterexample") or f.get("countermodel")
                    if not cex:
                        return MethodResult(
                            method="t3-g",
                            status=VerificationStatus.ERROR,
                            error_message="SMT solver reported SAT violation finding without required countermodel/counterexample.",
                            duration_s=duration
                        )
                    findings.append(MethodFinding(
                        property_id=f.get("property_id", res.get("violating_invariant", "contract_invariant_violation")),
                        description=f.get("description", "SMT solver found a reachable state violating contract invariant"),
                        counterexample=cex,
                        severity="violation"
                    ))
            else:
                cex = res.get("counterexample") or res.get("countermodel")
                if not cex:
                    return MethodResult(
                        method="t3-g",
                        status=VerificationStatus.ERROR,
                        error_message="SMT solver reported SAT without providing countermodel or counterexample evidence.",
                        duration_s=duration
                    )
                findings.append(MethodFinding(
                    property_id=res.get("violating_invariant", "contract_invariant_violation"),
                    description=f"SMT solver found a reachable state violating contract invariant within {bound_steps} steps",
                    counterexample=cex,
                    severity="violation"
                ))
            status = VerificationStatus.FAILED

        elif solver_status == "unsat":
            # UNSAT produces PASSED for the declared encoded model and bounded scope
            status = VerificationStatus.PASSED

        elif solver_status == "unknown":
            status = VerificationStatus.INCONCLUSIVE
            return MethodResult(
                method="t3-g",
                status=status,
                duration_s=duration,
                fault_count=0,
                findings=[],
                error_message=res.get("message", "SMT solver returned UNKNOWN (undecidable within configured step/time bound)."),
                details={
                    "solver": "Z3 Theorem Prover",
                    "solver_status": "unknown",
                    "bounds": res.get("bounds", {"max_sequence_length": bound_steps}),
                    "soundness_scope": f"Bounded proof: evaluation up to {bound_steps} transitions was inconclusive.",
                    "candidate_version": version,
                    "source_verification_claimed": source_claimed,
                    "source_conformance_status": "MODEL-LEVEL RESULT — SOURCE CONFORMANCE NOT ESTABLISHED" if not source_claimed else "SOURCE CONFORMANCE CLAIMED"
                }
            )

        # Distinguish model-level verification from source conformance
        if source_claimed:
            model_corr_text = f"Discrete state machine transition encoding corresponding to candidate Version {version} logic."
            scope_notice_text = f"Bounded proof: verifies absence of invariant violations up to {bound_steps} transitions."
            source_conf_status = "SOURCE CONFORMANCE CLAIMED"
        else:
            model_corr_text = "Model-level bounded verification. Source-to-model correspondence has not been independently established."
            scope_notice_text = (
                "Model-level bounded verification: verifies encoded discrete transition relations within declared bound. "
                "Source-to-model correspondence has not been independently validated for this project."
            )
            source_conf_status = "MODEL-LEVEL RESULT — SOURCE CONFORMANCE NOT ESTABLISHED"

        details = {
            "solver": "Z3 Theorem Prover",
            "solver_status": solver_status,
            "bounds": res.get("bounds", {"max_sequence_length": bound_steps}),
            "model_correspondence": model_corr_text,
            "soundness_scope": (
                f"Bounded proof: verifies absence of invariant violations up to {bound_steps} transitions. "
                "Does not guarantee absence of violations in deeper sequences or unbounded state spaces."
            ),
            "candidate_version": version,
            "source_verification_claimed": source_claimed,
            "source_conformance_status": source_conf_status,
            "scope_notice": scope_notice_text,
            "execution_boundary": "Isolated subprocess with sanitized environment"
        }

        return MethodResult(
            method="t3-g",
            status=status,
            duration_s=duration,
            fault_count=len(findings),
            findings=findings,
            details=details
        )

    except TimeoutError as te:
        return MethodResult(
            method="t3-g",
            status=VerificationStatus.TIMEOUT,
            error_message=str(te),
            duration_s=time.perf_counter() - t0
        )
    except Exception as e:
        return MethodResult(
            method="t3-g",
            status=VerificationStatus.ERROR,
            error_message=f"T3-G execution failed: {type(e).__name__}: {e}",
            duration_s=time.perf_counter() - t0
        )
    finally:
        if os.path.exists(marker_path):
            os.remove(marker_path)
