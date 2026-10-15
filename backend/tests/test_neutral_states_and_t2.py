"""Tests for initial neutral demonstration states, user/demo separation, and T2 double-capture."""
from pathlib import Path
import pytest
from provenance.verification.runners.t2 import run_t2_verification


def test_frontend_neutral_initial_states():
    frontend_dir = Path(__file__).resolve().parent.parent.parent / "frontend" / "js" / "views"

    # 1. entry.js must have neutral states and not claim precomputed 7 faults
    entry_js = (frontend_dir / "entry.js").read_text(encoding="utf-8")
    assert "Awaiting Verification" in entry_js
    assert "V1 &rarr; 7 Faults" not in entry_js
    assert "0 Violations (Clean)" not in entry_js

    # 2. projects.js must have user and demo separation and neutral demo status
    projects_js = (frontend_dir / "projects.js").read_text(encoding="utf-8")
    assert "user-projects-table-body" in projects_js
    assert "demo-projects-table-body" in projects_js
    assert "Awaiting Verification" in projects_js
    assert "V1: 7 faults" not in projects_js

    # 3. workstation.js must never auto-run verification on load
    workstation_js = (frontend_dir / "workstation.js").read_text(encoding="utf-8")
    assert "autorun" not in workstation_js.lower()
    assert "Verification suite not yet executed" in workstation_js


def test_t2_hypothesis_detects_double_capture_defect():
    """Verify that T2 property-based testing detects the double-capture defect on V1."""
    res_v1 = run_t2_verification("order-service", version="1", timeout_s=30)
    assert res_v1.status.value == "failed"
    assert res_v1.fault_count >= 1

    properties_failed = [f.property_id for f in res_v1.findings]
    assert "payment_cannot_be_captured_twice" in properties_failed

    # Also verify that on V2 (repaired), T2 detects 0 violations
    res_v2 = run_t2_verification("order-service", version="2", timeout_s=30)
    assert res_v2.status.value == "passed"
    assert res_v2.fault_count == 0
