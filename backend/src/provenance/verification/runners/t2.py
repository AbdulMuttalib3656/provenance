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

def run_t2_verification(project_id: str, version: str = "1", timeout_s: int = 30) -> MethodResult:
    """T2 Property-Based Testing Runner.
    
    Executes Hypothesis property-based state machine fuzzing in an isolated subprocess.
    Strictly validates harness output schemas, eliminates fail-open assumptions,
    and preserves genuine shrunk counterexamples.
    """
    t0 = time.perf_counter()
    from ...core.projects import get_project_dir, DEMO_PROJECTS, candidate_module_name
    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        return MethodResult(
            method="t2",
            status=VerificationStatus.ERROR,
            error_message=f"Project directory '{project_id}' does not exist",
            duration_s=0.0
        )

    harness_path = p_dir / "verification" / "hypothesis_harness.py"
    if not harness_path.is_file():
        return MethodResult(
            method="t2",
            status=VerificationStatus.UNSUPPORTED,
            duration_s=time.perf_counter() - t0,
            details={"message": f"T2 Property-Based Testing is unsupported for project '{project_id}': no Hypothesis harness found at {harness_path}. Use Preparation Workspace to generate a property harness."}
        )

    worker_script = WORKER_MARKER_PROLOGUE + """
import sys, json
from pathlib import Path
import importlib.util

project_id = sys.argv[1]
p_dir = Path(sys.argv[2]).resolve()
version = sys.argv[3]
harness_path = Path(sys.argv[4]).resolve()

if str(p_dir) not in sys.path:
    sys.path.insert(0, str(p_dir))
if str(p_dir / "src") not in sys.path:
    sys.path.insert(0, str(p_dir / "src"))

try:
    if project_id == "order-service":
        import os
        candidate_mod_name = os.environ["PROVENANCE_CANDIDATE_MODULE"]
        candidate_path = p_dir / "src" / f"{candidate_mod_name}.py"
        if not candidate_path.is_file():
            print("PROVENANCE_ERROR:Candidate module file not found: " + str(candidate_path))
            sys.exit(1)

        spec_c = importlib.util.spec_from_file_location(candidate_mod_name, str(candidate_path))
        candidate_mod = importlib.util.module_from_spec(spec_c)
        sys.modules[candidate_mod_name] = candidate_mod
        spec_c.loader.exec_module(candidate_mod)

        spec_h = importlib.util.spec_from_file_location("hypothesis_harness", str(harness_path))
        harness_mod = importlib.util.module_from_spec(spec_h)
        sys.modules["hypothesis_harness"] = harness_mod
        spec_h.loader.exec_module(harness_mod)

        res = harness_mod.run_order_service_hypothesis(
            service_cls=candidate_mod.OrderService,
            order_cls=candidate_mod.Order,
            invalid_transition_exc=candidate_mod.InvalidTransition,
            budget=25
        )
    else:
        spec_h = importlib.util.spec_from_file_location("prepared_hypothesis_harness", str(harness_path))
        harness_mod = importlib.util.module_from_spec(spec_h)
        sys.modules["prepared_hypothesis_harness"] = harness_mod
        spec_h.loader.exec_module(harness_mod)

        if hasattr(harness_mod, "run_prepared_hypothesis"):
            try:
                res = harness_mod.run_prepared_hypothesis(version=str(version))
            except TypeError:
                res = harness_mod.run_prepared_hypothesis()
        else:
            res = {"unsupported": True, "message": "Harness does not expose run_prepared_hypothesis() entry point."}

    print(_RESULT_MARKER + json.dumps(res, default=str))
except Exception as e:
    import traceback
    print("PROVENANCE_ERROR:" + str(e)); traceback.print_exc()
    sys.exit(1)
"""

    marker = new_result_marker()
    marker_fd, marker_path = tempfile.mkstemp(prefix="provenance-marker-")
    with os.fdopen(marker_fd, "w", encoding="utf-8") as fh:
        fh.write(marker)

    try:
        proc = run_isolated_command(
            [sys.executable, "-c", worker_script, project_id, str(p_dir), str(version), str(harness_path), marker_path],
            cwd=str(p_dir),
            timeout_s=timeout_s,
            extra_env={
                "PROVENANCE_CANDIDATE_VERSION": str(version),
                "PROVENANCE_CANDIDATE_MODULE": candidate_module_name(project_id, version) if project_id in DEMO_PROJECTS else "",
                "PYTHONPATH": os.pathsep.join([str(p_dir), str(p_dir / "src"), str(ROOT_DIR / "backend" / "src")] + ([os.environ["PYTHONPATH"]] if "PYTHONPATH" in os.environ else []))
            }
        )

        duration = time.perf_counter() - t0

        if proc.returncode != 0:
            err = proc.stderr or proc.stdout
            if "PROVENANCE_ERROR:" in err:
                err = err.split("PROVENANCE_ERROR:")[1].strip()
            return MethodResult(
                method="t2",
                status=VerificationStatus.ERROR,
                error_message=f"T2 worker execution failed: {err[:300]}",
                duration_s=duration
            )

        res_json = extract_marked_result(proc.stdout, marker)
        if res_json is None:
            return MethodResult(
                method="t2",
                status=VerificationStatus.ERROR,
                error_message="T2 worker exited without producing result payload.",
                duration_s=duration
            )

        try:
            res = json.loads(res_json)
        except json.JSONDecodeError as jde:
            return MethodResult(
                method="t2",
                status=VerificationStatus.ERROR,
                error_message=f"Malformed JSON in T2 result payload: {jde}",
                duration_s=duration
            )

        # Validate that result is a non-empty dictionary
        if not isinstance(res, dict) or not res:
            return MethodResult(
                method="t2",
                status=VerificationStatus.ERROR,
                error_message="T2 harness returned an empty or non-dictionary result payload.",
                duration_s=duration
            )

        # Handle explicit unsupported state
        if res.get("unsupported"):
            return MethodResult(
                method="t2",
                status=VerificationStatus.UNSUPPORTED,
                duration_s=duration,
                fault_count=0,
                findings=[],
                details={"message": res.get("message", "T2 unsupported")}
            )

        # STRICT VALIDATION: Remove fail-open behavior (passed = res.get("passed", True))
        is_passed: bool | None = None

        if "passed" in res:
            if not isinstance(res["passed"], bool):
                return MethodResult(
                    method="t2",
                    status=VerificationStatus.ERROR,
                    error_message=f"Malformed 'passed' field in T2 result: expected boolean, got {type(res['passed']).__name__}",
                    duration_s=duration
                )
            is_passed = res["passed"]
        elif "status" in res:
            status_str = str(res["status"]).strip().lower()
            if status_str == "passed":
                is_passed = True
            elif status_str == "failed":
                is_passed = False
            elif status_str == "unsupported":
                return MethodResult(
                    method="t2",
                    status=VerificationStatus.UNSUPPORTED,
                    duration_s=duration,
                    details={"message": res.get("message", "T2 unsupported")}
                )
            elif status_str in ("error", "timeout"):
                return MethodResult(
                    method="t2",
                    status=VerificationStatus[status_str.upper()],
                    error_message=res.get("error", f"T2 harness reported {status_str}"),
                    duration_s=duration
                )
            else:
                return MethodResult(
                    method="t2",
                    status=VerificationStatus.ERROR,
                    error_message=f"Invalid 'status' value in T2 result: '{res['status']}'",
                    duration_s=duration
                )
        else:
            # Missing explicit pass/fail determination - never assume passed
            return MethodResult(
                method="t2",
                status=VerificationStatus.ERROR,
                error_message="Missing explicit 'passed' or 'status' field in T2 result payload.",
                duration_s=duration
            )

        # Process violations and counterexamples
        raw_violations = res.get("violations")
        findings: list[MethodFinding] = []

        if raw_violations is not None:
            if not isinstance(raw_violations, list):
                return MethodResult(
                    method="t2",
                    status=VerificationStatus.ERROR,
                    error_message="Malformed 'violations' field in T2 result: expected list.",
                    duration_s=duration
                )
            for viol in raw_violations:
                if not isinstance(viol, dict):
                    return MethodResult(
                        method="t2",
                        status=VerificationStatus.ERROR,
                        error_message="Malformed violation item in T2 result: expected dict.",
                        duration_s=duration
                    )
                prop_id = viol.get("property") or viol.get("property_id") or "hypothesis_property_violation"
                desc = viol.get("description") or viol.get("error") or "Invariant violated under Hypothesis fuzzing"
                cex = viol.get("shrunk_example", {}).get("sequence") or viol.get("counterexample")
                if not cex:
                    # Missing counterexample on reported violation
                    return MethodResult(
                        method="t2",
                        status=VerificationStatus.ERROR,
                        error_message=f"Property violation '{prop_id}' reported without required counterexample evidence.",
                        duration_s=duration
                    )
                findings.append(MethodFinding(
                    property_id=prop_id,
                    description=desc,
                    counterexample=cex,
                    severity="violation"
                ))

        # Check for single-violation top-level fields if violations list was empty
        if not is_passed and not findings:
            cex = res.get("counterexample")
            if cex:
                findings.append(MethodFinding(
                    property_id=res.get("failing_property", "hypothesis_property_violation"),
                    description=res.get("error", "Property assertion failed under Hypothesis fuzzing"),
                    counterexample=cex,
                    severity="violation"
                ))
            else:
                # Reported failure but provided no counterexample
                return MethodResult(
                    method="t2",
                    status=VerificationStatus.ERROR,
                    error_message="T2 reported failure without providing counterexample evidence.",
                    duration_s=duration
                )

        # Contradiction check: reported passed=True but returned violations
        if is_passed and findings:
            return MethodResult(
                method="t2",
                status=VerificationStatus.ERROR,
                error_message="Contradictory T2 result: reported passed=True but returned non-empty violations.",
                duration_s=duration
            )

        status = VerificationStatus.PASSED if is_passed else VerificationStatus.FAILED

        # Build details without fabricated property or example counts
        details = {
            "properties_verified": res.get("properties_verified"),
            "budget_examples": res.get("budget_examples") or res.get("generated_cases"),
            "candidate_version": version,
            "execution_boundary": "Isolated subprocess with sanitized environment"
        }
        if "seed" in res:
            details["seed"] = res["seed"]
        if "runtime_s" in res:
            details["harness_runtime_s"] = res["runtime_s"]

        return MethodResult(
            method="t2",
            status=status,
            duration_s=duration,
            fault_count=len(findings),
            findings=findings,
            details=details
        )

    except TimeoutError as te:
        return MethodResult(
            method="t2",
            status=VerificationStatus.TIMEOUT,
            error_message=str(te),
            duration_s=time.perf_counter() - t0
        )
    except Exception as e:
        return MethodResult(
            method="t2",
            status=VerificationStatus.ERROR,
            error_message=f"T2 execution failed: {type(e).__name__}: {e}",
            duration_s=time.perf_counter() - t0
        )
    finally:
        if os.path.exists(marker_path):
            os.remove(marker_path)
