from __future__ import annotations
import subprocess
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from provenance.verification.runners.base import VerificationStatus, MethodResult
from provenance.verification.runners.t1 import run_t1_verification
from provenance.verification.runners.t2 import run_t2_verification
from provenance.verification.runners.t3_g import run_t3_g_verification
from provenance.security.sandbox import (
    sanitize_environment,
    validate_safe_path,
    SecurityViolationError,
    SENSITIVE_ENV_VARS,
    MAX_BOUNDED_OUTPUT_CHARS
)

# ==============================================================================
# 1. T1 Regression Tests (Parser, Exit Codes, Output Agreement, Error Separation)
# ==============================================================================

def test_t1_normal_passing_demo_project():
    """Verify T1 passing suite on Order Service V2."""
    res = run_t1_verification("order-service", version="2", timeout_s=30)
    assert res.status == VerificationStatus.PASSED
    assert res.fault_count == 0
    assert res.details["passed"] == 7
    assert res.details["failed"] == 0
    assert res.details["errors"] == 0
    assert res.details["exit_code"] == 0

def test_t1_failing_assertions_demo_project():
    """Verify T1 failing assertions on Order Service V1."""
    res = run_t1_verification("order-service", version="1", timeout_s=30)
    assert res.status == VerificationStatus.FAILED
    assert res.fault_count == 3
    assert res.details["passed"] == 4
    assert res.details["failed"] == 3
    assert res.details["errors"] == 0
    assert res.details["exit_code"] != 0
    property_ids = [f.property_id for f in res.findings]
    assert "test_cancelled_order_cannot_ship" in property_ids
    assert "test_payment_cannot_be_captured_twice" in property_ids

def test_t1_runner_error_distinguished_from_assertion_failure():
    """Runner errors (e.g. syntax/import error without assertion failures) produce ERROR."""
    fake_proc = subprocess.CompletedProcess(
        args=["python", "test.py"],
        returncode=1,
        stdout="",
        stderr="Traceback (most recent call last):\n  File 'test.py', line 1\n    import nonexistent_pkg\nModuleNotFoundError: No module named 'nonexistent_pkg'"
    )
    with patch("provenance.verification.runners.t1.run_isolated_command", return_value=fake_proc):
        res = run_t1_verification("order-service", version="1")
        assert res.status == VerificationStatus.ERROR
        assert res.fault_count == 0
        assert len(res.findings) >= 1
        assert res.findings[0].severity == "error"

def test_t1_never_reports_passed_on_non_zero_exit_code():
    """A process exiting with non-zero returncode must never produce PASSED, even if text says passed."""
    fake_proc = subprocess.CompletedProcess(
        args=["python", "test.py"],
        returncode=2,
        stdout="7 passed, 0 failed",
        stderr="Process killed by signal"
    )
    with patch("provenance.verification.runners.t1.run_isolated_command", return_value=fake_proc):
        res = run_t1_verification("order-service", version="2")
        assert res.status != VerificationStatus.PASSED
        assert res.status == VerificationStatus.ERROR

def test_t1_malformed_output_handling():
    """Malformed output without standard summary counts lines or flags non-zero exit."""
    fake_proc = subprocess.CompletedProcess(
        args=["python", "test.py"],
        returncode=0,
        stdout="Arbitrary unstructured logging\nNo tests were matched",
        stderr=""
    )
    with patch("provenance.verification.runners.t1.run_isolated_command", return_value=fake_proc):
        res = run_t1_verification("order-service", version="2")
        assert res.status == VerificationStatus.UNSUPPORTED

def test_t1_unsupported_project():
    """Project without test files produces ERROR or UNSUPPORTED."""
    res = run_t1_verification("nonexistent-project-xyz", version="1")
    assert res.status == VerificationStatus.ERROR

# ==============================================================================
# 2. T2 Regression Tests (Fail-Open Removal, Schema Validation, Counterexamples)
# ==============================================================================

def test_t2_valid_passing_demo_project():
    """Verify T2 passing result on Order Service V2."""
    res = run_t2_verification("order-service", version="2", timeout_s=30)
    assert res.status == VerificationStatus.PASSED
    assert res.fault_count == 0
    assert len(res.findings) == 0

def test_t2_valid_failing_with_counterexample():
    """Verify T2 failing result with genuine shrunk counterexample on V1."""
    res = run_t2_verification("order-service", version="1", timeout_s=30)
    assert res.status == VerificationStatus.FAILED
    assert res.fault_count >= 1
    finding = next(f for f in res.findings if f.property_id == "payment_cannot_be_captured_twice")
    assert finding.counterexample is not None
    assert len(finding.counterexample) > 0

def test_t2_missing_passed_and_status_produces_error():
    """Payload missing both 'passed' and 'status' produces ERROR."""
    fake_payload = '{"properties_verified": 4, "generated_cases": 100}'
    fake_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=f"PROVENANCE_RESULT_START:{fake_payload}",
        stderr=""
    )
    with patch("provenance.verification.runners.t2.run_isolated_command", return_value=fake_proc):
        res = run_t2_verification("order-service", version="1")
        assert res.status == VerificationStatus.ERROR
        assert "Missing explicit 'passed' or 'status'" in (res.error_message or "")

def test_t2_malformed_json_produces_error():
    """Malformed JSON from worker produces ERROR."""
    fake_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout="PROVENANCE_RESULT_START:{invalid json content...",
        stderr=""
    )
    with patch("provenance.verification.runners.t2.run_isolated_command", return_value=fake_proc):
        res = run_t2_verification("order-service", version="1")
        assert res.status == VerificationStatus.ERROR
        assert "Malformed JSON" in (res.error_message or "")

def test_t2_empty_result_produces_error():
    """Empty dictionary result produces ERROR."""
    fake_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout="PROVENANCE_RESULT_START:{}",
        stderr=""
    )
    with patch("provenance.verification.runners.t2.run_isolated_command", return_value=fake_proc):
        res = run_t2_verification("order-service", version="1")
        assert res.status == VerificationStatus.ERROR

def test_t2_missing_counterexample_on_violation_produces_error():
    """Violation reported without counterexample must produce ERROR (not FAILED or PASSED)."""
    fake_payload = '{"status": "failed", "violations": [{"property": "prop_a", "description": "failed", "counterexample": null}]}'
    fake_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=f"PROVENANCE_RESULT_START:{fake_payload}",
        stderr=""
    )
    with patch("provenance.verification.runners.t2.run_isolated_command", return_value=fake_proc):
        res = run_t2_verification("order-service", version="1")
        assert res.status == VerificationStatus.ERROR
        assert "without required counterexample" in (res.error_message or "")

def test_t2_contradictory_passed_with_violations_produces_error():
    """Contradictory passed=True with non-empty violations produces ERROR."""
    fake_payload = '{"passed": true, "violations": [{"property": "prop_a", "counterexample": ["step1"]}]}'
    fake_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=f"PROVENANCE_RESULT_START:{fake_payload}",
        stderr=""
    )
    with patch("provenance.verification.runners.t2.run_isolated_command", return_value=fake_proc):
        res = run_t2_verification("order-service", version="1")
        assert res.status == VerificationStatus.ERROR
        assert "Contradictory" in (res.error_message or "")

def test_t2_no_fabricated_metrics():
    """T2 details must not default to 100 or fabricate verified property counts."""
    fake_payload = '{"passed": true}'
    fake_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=f"PROVENANCE_RESULT_START:{fake_payload}",
        stderr=""
    )
    with patch("provenance.verification.runners.t2.run_isolated_command", return_value=fake_proc):
        res = run_t2_verification("order-service", version="1")
        assert res.status == VerificationStatus.PASSED
        assert res.details.get("properties_verified") is None
        assert res.details.get("budget_examples") is None

# ==============================================================================
# 3. T3-G Regression Tests (SMT Result Integrity & Source Correspondence)
# ==============================================================================

def test_t3_g_project_name_never_claims_source_correspondence():
    """order-service must NOT be given source verification claim simply because of its project ID."""
    res = run_t3_g_verification("order-service", version="2", timeout_s=30)
    assert res.details["source_verification_claimed"] is False
    assert res.details["source_conformance_status"] == "MODEL-LEVEL RESULT — SOURCE CONFORMANCE NOT ESTABLISHED"
    assert "Source-to-model correspondence has not been independently established" in res.details["model_correspondence"]

def test_t3_g_sat_valid_countermodel_produces_failed():
    """SAT with countermodel produces FAILED on Order Service V1."""
    res = run_t3_g_verification("order-service", version="1", timeout_s=30)
    assert res.status == VerificationStatus.FAILED
    assert res.fault_count >= 1
    finding = res.findings[0]
    assert finding.counterexample is not None
    assert res.details["solver_status"] == "sat"

def test_t3_g_unsat_produces_passed_for_bounded_scope():
    """UNSAT produces PASSED for bounded discrete model on Order Service V2."""
    res = run_t3_g_verification("order-service", version="2", timeout_s=30)
    assert res.status == VerificationStatus.PASSED
    assert res.fault_count == 0
    assert res.details["solver_status"] == "unsat"
    assert res.details["bounds"]["max_sequence_length"] == 6

def test_t3_g_sat_without_countermodel_produces_error():
    """SAT reported without countermodel or violation findings must produce ERROR."""
    fake_payload = '{"solver_status": "sat", "bound_steps": 6}'
    fake_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=f"PROVENANCE_RESULT_START:{fake_payload}",
        stderr=""
    )
    with patch("provenance.verification.runners.t3_g.run_isolated_command", return_value=fake_proc):
        res = run_t3_g_verification("order-service", version="1")
        assert res.status == VerificationStatus.ERROR
        assert "without providing countermodel" in (res.error_message or "")

def test_t3_g_unknown_solver_status_produces_inconclusive():
    """UNKNOWN solver outcome must produce INCONCLUSIVE, never PASSED."""
    fake_payload = '{"solver_status": "unknown", "bound_steps": 6, "message": "Solver timed out"}'
    fake_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=f"PROVENANCE_RESULT_START:{fake_payload}",
        stderr=""
    )
    with patch("provenance.verification.runners.t3_g.run_isolated_command", return_value=fake_proc):
        res = run_t3_g_verification("order-service", version="1")
        assert res.status == VerificationStatus.INCONCLUSIVE
        assert res.status != VerificationStatus.PASSED

def test_t3_g_malformed_solver_output_produces_error():
    """Invalid or missing solver_status produces ERROR."""
    fake_payload = '{"solver_status": "invalid_status", "bound_steps": 6}'
    fake_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=f"PROVENANCE_RESULT_START:{fake_payload}",
        stderr=""
    )
    with patch("provenance.verification.runners.t3_g.run_isolated_command", return_value=fake_proc):
        res = run_t3_g_verification("order-service", version="1")
        assert res.status == VerificationStatus.ERROR

# ==============================================================================
# 4. Execution Security Tests (Subprocess Isolation, Env, Traversal, Boundaries)
# ==============================================================================

def test_security_sensitive_env_vars_sanitized():
    """Sensitive environment variables are stripped from subprocess environment."""
    test_env = {
        "PATH": "/usr/bin",
        "GROQ_API_KEY": "secret_groq_key",
        "OPENAI_API_KEY": "secret_openai_key",
        "AWS_SECRET_ACCESS_KEY": "secret_aws",
        "CUSTOM_VAR": "safe_value"
    }
    sanitized = sanitize_environment(test_env)
    for var in SENSITIVE_ENV_VARS:
        assert var not in sanitized
    assert sanitized["CUSTOM_VAR"] == "safe_value"

def test_security_path_traversal_and_null_byte_blocked():
    """Path validation blocks null bytes and directory traversal escaping base."""
    base = Path.cwd()
    with pytest.raises(SecurityViolationError, match="Null byte"):
        validate_safe_path("sub/file\0.py", base)
    with pytest.raises(SecurityViolationError, match="Path traversal blocked"):
        validate_safe_path("../../outside.py", base)

def test_security_bounded_output_limit():
    """MAX_BOUNDED_OUTPUT_CHARS constant is defined and bounded."""
    assert MAX_BOUNDED_OUTPUT_CHARS <= 500_000
    assert MAX_BOUNDED_OUTPUT_CHARS >= 10_000

@pytest.fixture(autouse=True)
def _fixed_result_marker(monkeypatch):
    """Mocked worker output below uses a fixed marker instead of the per-run one."""
    from provenance.verification.runners import t2, t3_g

    for mod in (t2, t3_g):
        monkeypatch.setattr(mod, "new_result_marker", lambda: "PROVENANCE_RESULT_START:")

