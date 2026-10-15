from __future__ import annotations
import re
import sys
import time
from pathlib import Path
from ...config import ROOT_DIR
from ...security.sandbox import run_isolated_command
from .base import MethodResult, MethodFinding, VerificationStatus

def run_t1_verification(project_id: str, version: str = "1", timeout_s: int = 30) -> MethodResult:
    t0 = time.perf_counter()
    p_dir = ROOT_DIR / "projects" / project_id
    if not p_dir.is_dir():
        return MethodResult(
            method="t1",
            status=VerificationStatus.ERROR,
            error_message=f"Project directory '{project_id}' does not exist",
            duration_s=0.0
        )

    # Resolve test script
    test_file = p_dir / "tests" / f"test_{project_id.split('-')[0]}s.py"
    if not test_file.is_file():
        # Fallback to any test file in tests/
        test_files = list((p_dir / "tests").glob("test_*.py"))
        if not test_files:
            return MethodResult(
                method="t1",
                status=VerificationStatus.UNSUPPORTED,
                error_message=f"No T1 test suite found for project '{project_id}'",
                duration_s=time.perf_counter() - t0
            )
        test_file = test_files[0]

    # Configure candidate module selection
    env_overrides = {}
    if project_id == "order-service":
        candidate_module = "order_service_v2" if str(version) in ("2", "v2") else "order_service"
        env_overrides["PROVENANCE_CANDIDATE_MODULE"] = candidate_module

    try:
        proc = run_isolated_command(
            [sys.executable, str(test_file)],
            cwd=p_dir,
            timeout_s=timeout_s,
            extra_env=env_overrides
        )
    except TimeoutError:
        return MethodResult(
            method="t1",
            status=VerificationStatus.TIMEOUT,
            error_message=f"T1 test suite timed out after {timeout_s}s",
            duration_s=time.perf_counter() - t0
        )
    except Exception as e:
        return MethodResult(
            method="t1",
            status=VerificationStatus.ERROR,
            error_message=f"Runner execution failed: {e}",
            duration_s=time.perf_counter() - t0
        )

    duration = time.perf_counter() - t0
    stdout = proc.stdout
    findings: list[MethodFinding] = []

    # Parse test outcomes from stdout
    for line in stdout.splitlines():
        line = line.strip()
        if line.startswith("FAIL"):
            # Format: FAIL  test_name: description
            parts = line.split(":", 1)
            test_name = parts[0].replace("FAIL", "").strip()
            desc = parts[1].strip() if len(parts) > 1 else "Test assertion failed"
            findings.append(MethodFinding(
                property_id=test_name,
                description=desc,
                severity="violation"
            ))

    passed_count = len(re.findall(r"\bPASS\b", stdout))
    failed_count = len(findings)

    # In case the test runner exited with non-zero without explicit FAIL lines
    if proc.returncode != 0 and failed_count == 0:
        failed_count = 1
        findings.append(MethodFinding(
            property_id="t1_suite_exit_error",
            description=proc.stderr.strip() or stdout.strip() or "Test runner process exited with error",
            severity="error"
        ))

    status = VerificationStatus.PASSED if (proc.returncode == 0 and failed_count == 0) else VerificationStatus.FAILED

    return MethodResult(
        method="t1",
        status=status,
        duration_s=duration,
        fault_count=failed_count,
        findings=findings,
        details={
            "tests_run": passed_count + failed_count,
            "passed": passed_count,
            "failed": failed_count,
            "candidate_version": version,
            "exit_code": proc.returncode,
        }
    )
