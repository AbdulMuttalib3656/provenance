from __future__ import annotations
import re
import sys
import time
from pathlib import Path
from ...config import ROOT_DIR
from ...core.projects import get_project_dir, DEMO_PROJECTS
from ...security.sandbox import run_isolated_command
from .base import MethodResult, MethodFinding, VerificationStatus

def run_t1_verification(project_id: str, version: str = "1", timeout_s: int = 30) -> MethodResult:
    t0 = time.perf_counter()
    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        return MethodResult(
            method="t1",
            status=VerificationStatus.ERROR,
            error_message=f"Project directory '{project_id}' does not exist",
            duration_s=0.0
        )

    # Resolve test script for demo vs custom projects
    if project_id in DEMO_PROJECTS:
        test_file = p_dir / "tests" / f"test_{project_id.split('-')[0]}s.py"
        if not test_file.is_file():
            test_files = list((p_dir / "tests").glob("test_*.py"))
            if not test_files:
                return MethodResult(
                    method="t1",
                    status=VerificationStatus.UNSUPPORTED,
                    error_message=f"No T1 test suite found for project '{project_id}'",
                    duration_s=time.perf_counter() - t0
                )
            test_file = test_files[0]

        env_overrides = {}
        if project_id == "order-service":
            candidate_module = "order_service_v2" if str(version) in ("2", "v2") else "order_service"
            env_overrides["PROVENANCE_CANDIDATE_MODULE"] = candidate_module

        cmd = [sys.executable, str(test_file)]
    else:
        # Custom user-imported project
        test_files = [
            f for f in p_dir.rglob("test_*.py")
            if not any(part.startswith((".", "__pycache__")) for part in f.parts)
        ]
        if not test_files:
            return MethodResult(
                method="t1",
                status=VerificationStatus.UNSUPPORTED,
                error_message=f"No deterministic test suite found in project '{project_id}' (e.g. tests/test_*.py).",
                duration_s=time.perf_counter() - t0,
                details={
                    "tests_run": 0,
                    "passed": 0,
                    "failed": 0,
                    "notice": "Add test_*.py files to enable T1 execution."
                }
            )

        test_file = test_files[0]
        env_overrides = {}
        cmd = [sys.executable, "-m", "pytest", str(test_file), "-v"]

    try:
        proc = run_isolated_command(
            cmd,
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
    stderr = proc.stderr
    combined_output = f"{stdout}\n{stderr}"
    findings: list[MethodFinding] = []

    # Parse test outcomes from stdout / pytest format
    for line in combined_output.splitlines():
        line = line.strip()
        # Custom runner format: FAIL test_name: description
        if line.startswith("FAIL "):
            parts = line.split(":", 1)
            test_name = parts[0].replace("FAIL", "").strip()
            desc = parts[1].strip() if len(parts) > 1 else "Test assertion failed"
            findings.append(MethodFinding(
                property_id=test_name,
                description=desc,
                severity="violation"
            ))
        # Pytest format: test_foo.py::test_bar FAILED [100%]
        elif "::" in line and " FAILED" in line:
            test_name = line.split("::", 1)[1].split()[0]
            findings.append(MethodFinding(
                property_id=test_name,
                description=f"Deterministic test assertion failed in {test_name}",
                severity="violation"
            ))

    passed_count = len(re.findall(r"::\w+\s+PASSED|PASS", combined_output))
    failed_count = len(findings)

    # In case pytest exited with non-zero without matching FAILED lines
    if proc.returncode != 0 and failed_count == 0:
        failed_count = 1
        findings.append(MethodFinding(
            property_id="t1_suite_exit_error",
            description=stderr.strip() or stdout.strip() or "Test runner process exited with error",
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
            "test_file": str(test_file.relative_to(p_dir)) if test_file.is_relative_to(p_dir) else test_file.name
        }
    )
