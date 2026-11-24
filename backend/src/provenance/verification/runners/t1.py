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
    """T1 Deterministic Unit & Boundary Test Runner.
    
    Executes test suites in an isolated subprocess. Parses test outcomes,
    correctly distinguishes assertion failures from runner errors, and guarantees
    that unsuccessful processes never produce a passing result.
    """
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

        # If test script has a standalone execution block (__main__), run directly.
        # Otherwise, invoke pytest runner to discover and run test functions.
        has_standalone_runner = False
        try:
            code_text = test_file.read_text(encoding="utf-8", errors="ignore")
            if "__main__" in code_text:
                has_standalone_runner = True
        except Exception:
            pass

        if has_standalone_runner:
            cmd = [sys.executable, str(test_file)]
        else:
            cmd = [sys.executable, "-m", "pytest", str(test_file), "-v"]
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
        env_overrides = {"PROVENANCE_CANDIDATE_VERSION": str(version)}
        test_args = [str(f) for f in test_files]
        cmd = [sys.executable, "-m", "pytest"] + test_args + ["-v"]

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

    passed_count = 0
    failed_count = 0
    error_count = 0

    # 1. Check for standard pytest summary line: e.g. '= 5 passed, 2 failed in 0.12s ='
    pytest_summary_match = re.search(
        r"=+\s*(?:(?P<passed>\d+)\s+passed)?(?:,?\s*(?P<failed>\d+)\s+failed)?(?:,?\s*(?P<errors>\d+)\s+error(?:s)?)?.*=+",
        combined_output
    )

    # 2. Check for custom runner summary line: e.g. '5 passed, 2 failed'
    custom_summary_match = re.search(
        r"(?P<passed>\d+)\s+passed,\s*(?P<failed>\d+)\s+failed(?:,\s*(?P<errors>\d+)\s+error(?:s)?)?",
        combined_output
    )

    # 3. Parse individual line outcomes and record findings
    parsed_passed = 0
    parsed_failed = 0
    parsed_errors = 0

    for raw_line in combined_output.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        # Custom runner FAIL: 'FAIL test_name: description' or '  FAIL  test_name: description'
        if line.startswith("FAIL ") or line.startswith("FAIL\t"):
            parsed_failed += 1
            body = line[4:].strip()
            parts = body.split(":", 1)
            test_name = parts[0].strip()
            desc = parts[1].strip() if len(parts) > 1 else "Test assertion failed"
            findings.append(MethodFinding(
                property_id=test_name,
                description=desc,
                severity="violation"
            ))

        # Custom runner ERR: 'ERR test_name: description' or '  ERR   test_name: description'
        elif line.startswith("ERR ") or line.startswith("ERR\t"):
            parsed_errors += 1
            body = line[3:].strip()
            parts = body.split(":", 1)
            test_name = parts[0].strip()
            desc = parts[1].strip() if len(parts) > 1 else "Test runner execution error"
            findings.append(MethodFinding(
                property_id=test_name,
                description=desc,
                severity="error"
            ))

        # Custom runner PASS: 'PASS test_name' or '  PASS  test_name'
        elif line.startswith("PASS ") or line.startswith("PASS\t"):
            parsed_passed += 1

        # Pytest test line: 'path/to/test.py::test_name FAILED [ 50%]'
        elif "::" in line and re.search(r"::\S+\s+FAILED", line):
            parsed_failed += 1
            test_name = line.split("::", 1)[1].split()[0]
            findings.append(MethodFinding(
                property_id=test_name,
                description=f"Deterministic test assertion failed in {test_name}",
                severity="violation"
            ))

        # Pytest error line: 'path/to/test.py::test_name ERROR [ 50%]'
        elif "::" in line and re.search(r"::\S+\s+ERROR", line):
            parsed_errors += 1
            test_name = line.split("::", 1)[1].split()[0]
            findings.append(MethodFinding(
                property_id=test_name,
                description=f"Deterministic test runner error in {test_name}",
                severity="error"
            ))

        # Pytest passed line: 'path/to/test.py::test_name PASSED [ 50%]'
        elif "::" in line and re.search(r"::\S+\s+PASSED", line):
            parsed_passed += 1

        # Pytest collection error: 'ERROR collecting test_foo.py'
        elif line.startswith("ERROR collecting "):
            parsed_errors += 1
            file_name = line.replace("ERROR collecting ", "").strip()
            findings.append(MethodFinding(
                property_id=f"collection_error_{file_name}",
                description=f"Pytest error during test collection in {file_name}",
                severity="error"
            ))

    # Determine counts based on summary lines or line parsing
    if pytest_summary_match and any(pytest_summary_match.groups()):
        passed_count = int(pytest_summary_match.group("passed") or 0)
        failed_count = int(pytest_summary_match.group("failed") or 0)
        error_count = int(pytest_summary_match.group("errors") or 0)
    elif custom_summary_match:
        passed_count = int(custom_summary_match.group("passed") or 0)
        failed_count = int(custom_summary_match.group("failed") or 0)
        error_count = int(custom_summary_match.group("errors") or 0)
    else:
        passed_count = parsed_passed
        failed_count = parsed_failed
        error_count = parsed_errors

    # CRITICAL: Never report a passing result when the test process exits unsuccessfully
    if proc.returncode != 0:
        if failed_count == 0 and error_count == 0:
            # Subprocess failed without standard test failures (e.g., Python crash, syntax error, import error)
            error_count = 1
            findings.append(MethodFinding(
                property_id="t1_runner_exit_error",
                description=stderr.strip() or stdout.strip() or f"Test runner process exited with non-zero code {proc.returncode}",
                severity="error"
            ))
        
        # Distinguish assertion failures from runner errors
        if failed_count > 0:
            status = VerificationStatus.FAILED
        else:
            status = VerificationStatus.ERROR
    else:
        # Process exited 0
        if failed_count == 0 and error_count == 0 and passed_count > 0:
            status = VerificationStatus.PASSED
        elif failed_count > 0:
            status = VerificationStatus.FAILED
        elif error_count > 0:
            status = VerificationStatus.ERROR
        else:
            # 0 tests run
            status = VerificationStatus.UNSUPPORTED

    total_faults = len([f for f in findings if f.severity == "violation"])

    return MethodResult(
        method="t1",
        status=status,
        duration_s=duration,
        fault_count=total_faults,
        findings=findings,
        details={
            "tests_run": passed_count + failed_count + error_count,
            "passed": passed_count,
            "failed": failed_count,
            "errors": error_count,
            "candidate_version": version,
            "exit_code": proc.returncode,
            "test_file": str(test_file.relative_to(p_dir)) if test_file.is_relative_to(p_dir) else test_file.name
        }
    )
