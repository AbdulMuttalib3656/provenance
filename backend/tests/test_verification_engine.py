from __future__ import annotations
import os
import sys
import tempfile
from pathlib import Path
import pytest
from starlette.testclient import TestClient

from provenance.config import ROOT_DIR, get_settings
from provenance.api.app import app
from provenance.storage.db import init_db, get_run, list_runs
from provenance.verification import ACTIVE_METHODS, is_active_method
from provenance.verification.runners import VerificationStatus
from provenance.verification.orchestrator import (
    execute_verification_pipeline,
    VerificationRequestError,
)

client = TestClient(app)

# ==============================================================================
# 1. Allowlist & Dispatch Path Validation Tests
# ==============================================================================

def test_active_methods_strict_allowlist():
    assert ACTIVE_METHODS == ["t1", "t2", "t3-g", "t3-l"]
    assert not is_active_method("t2-enhanced")
    assert not is_active_method("independent-oracle")
    assert not is_active_method("random-tool")

def test_rejection_of_unsupported_methods():
    with pytest.raises(VerificationRequestError) as exc_info:
        execute_verification_pipeline("order-service", version="1", methods=["t2-enhanced"])
    assert "t2-enhanced" in str(exc_info.value)
    assert "Active methods are" in str(exc_info.value)

    with pytest.raises(VerificationRequestError) as exc_info2:
        execute_verification_pipeline("order-service", version="1", methods=["independent-oracle"])
    assert "independent-oracle" in str(exc_info2.value)

# ==============================================================================
# 2. Candidate-Specific Verification: Faulty (V1) vs Passing (V2)
# ==============================================================================

def test_order_service_v1_faulty_candidate():
    res = execute_verification_pipeline("order-service", version="1", methods=["t1", "t2", "t3-g"])
    assert res["status"] == "failed"
    assert res["fault_count"] > 0
    assert res["version"] == "1"

    # T1 Conventional Testing findings
    t1 = res["results"]["t1"]
    assert t1["status"] == "failed"
    assert t1["fault_count"] >= 2
    f_props = [f["property_id"] for f in t1["findings"]]
    assert "test_cancelled_order_cannot_ship" in f_props
    assert "test_payment_cannot_be_captured_twice" in f_props

    # T2 Property-Based Testing findings
    t2 = res["results"]["t2"]
    assert t2["status"] == "failed"
    assert len(t2["findings"]) > 0
    assert any("cancelled_orders_cannot_ship" in f["property_id"] for f in t2["findings"])

    # T3-G Bounded SMT findings
    t3g = res["results"]["t3-g"]
    assert t3g["status"] == "failed"
    assert t3g["details"]["solver_status"] == "sat"
    assert len(t3g["findings"]) > 0

def test_order_service_v2_repaired_candidate():
    res = execute_verification_pipeline("order-service", version="2", methods=["t1", "t2", "t3-g"])
    assert res["status"] == "passed"
    assert res["fault_count"] == 0
    assert res["version"] == "2"

    # All active methods pass on V2
    assert res["results"]["t1"]["status"] == "passed"
    assert res["results"]["t1"]["fault_count"] == 0
    assert res["results"]["t2"]["status"] == "passed"
    assert res["results"]["t2"]["fault_count"] == 0
    assert res["results"]["t3-g"]["status"] == "passed"
    assert res["results"]["t3-g"]["details"]["solver_status"] == "unsat"

def test_clean_reference_passes_zero_faults():
    res = execute_verification_pipeline("clean-reference", version="1", methods=["t1"])
    assert res["status"] == "passed"
    assert res["fault_count"] == 0
    assert res["results"]["t1"]["status"] == "passed"

# ==============================================================================
# 3. Unsupported Method & Fallback Handling
# ==============================================================================

def test_unsupported_method_reporting():
    # clean-reference has no T2 or T3-G harness configured
    res = execute_verification_pipeline("clean-reference", version="1", methods=["t2", "t3-g"])
    assert res["results"]["t2"]["status"] == "unsupported"
    assert res["results"]["t3-g"]["status"] == "unsupported"
    # An unsupported method must not be masked as passed
    assert res["status"] != "passed"

# ==============================================================================
# 4. T3-G Soundness, Correspondence & Bounded Disclosure
# ==============================================================================

def test_t3_g_bounded_disclosure():
    res = execute_verification_pipeline("order-service", version="2", methods=["t3-g"])
    t3g = res["results"]["t3-g"]
    details = t3g["details"]
    assert "bounds" in details
    assert "model_correspondence" in details
    assert "soundness_scope" in details
    assert "Bounded proof" in details["soundness_scope"]
    assert details["bounds"]["max_sequence_length"] == 6

# ==============================================================================
# 5. T3-L Provider-Unavailable & Offline Validation
# ==============================================================================

def test_t3_l_provider_unavailable():
    # Ensure GROQ_API_KEY is not set for this test
    old_key = os.environ.pop("GROQ_API_KEY", None)
    try:
        res = execute_verification_pipeline("order-service", version="1", methods=["t3-l"])
        t3l = res["results"]["t3-l"]
        assert t3l["status"] == "provider_unavailable"
        assert t3l["details"]["provider_configured"] is False
        assert "offline_validation" in t3l["details"]
        assert t3l["details"]["offline_validation"]["total_properties"] > 0
    finally:
        if old_key is not None:
            os.environ["GROQ_API_KEY"] = old_key

# ==============================================================================
# 6. Candidate Immutability
# ==============================================================================

def test_candidate_files_immutable_during_verification():
    v1_file = ROOT_DIR / "projects" / "order-service" / "src" / "order_service.py"
    v2_file = ROOT_DIR / "projects" / "order-service" / "src" / "order_service_v2.py"

    v1_content_before = v1_file.read_bytes()
    v2_content_before = v2_file.read_bytes()

    # Execute multiple verification runs on V1 and V2
    execute_verification_pipeline("order-service", version="1", methods=["t1", "t2", "t3-g"])
    execute_verification_pipeline("order-service", version="2", methods=["t1", "t2", "t3-g"])

    assert v1_file.read_bytes() == v1_content_before, "V1 candidate was modified during verification!"
    assert v2_file.read_bytes() == v2_content_before, "V2 candidate was modified during verification!"

# ==============================================================================
# 7. Persistence & Run Retrieval
# ==============================================================================

def test_pipeline_persistence_lifecycle():
    with tempfile.TemporaryDirectory() as td:
        db_p = Path(td) / "engine_test.db"
        init_db(db_p)

        res = execute_verification_pipeline("order-service", version="1", methods=["t1"], db_path=db_p)
        run_id = res["run_id"]

        saved = get_run(run_id, path=db_p)
        assert saved is not None
        assert saved["run_id"] == run_id
        assert saved["project_id"] == "order-service"
        assert saved["status"] == "failed"
        assert saved["fault_count"] == 3
        assert "t1" in saved["methods"]

        runs = list_runs(project_id="order-service", path=db_p)
        assert any(r["run_id"] == run_id for r in runs)

# ==============================================================================
# 8. Invalid Project & Candidate Version Rejection
# ==============================================================================

def test_invalid_project_and_version():
    with pytest.raises(VerificationRequestError):
        execute_verification_pipeline("invalid-project", version="1", methods=["t1"])

    with pytest.raises(VerificationRequestError):
        execute_verification_pipeline("order-service", version="version-99", methods=["t1"])

# ==============================================================================
# 9. API Verification Endpoints
# ==============================================================================

def test_api_verify_endpoint_success():
    req = {"project_id": "order-service", "version": "1", "methods": ["t1"]}
    res = client.post("/api/verify", json=req)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "failed"
    assert data["fault_count"] == 3
    assert "t1" in data["results"]

def test_api_verify_endpoint_rejects_t2_enhanced():
    req = {"project_id": "order-service", "version": "1", "methods": ["t2-enhanced"]}
    res = client.post("/api/verify", json=req)
    assert res.status_code == 400
    assert "t2-enhanced" in res.json()["detail"]

def test_api_verify_endpoint_rejects_invalid_version():
    req = {"project_id": "order-service", "version": "404", "methods": ["t1"]}
    res = client.post("/api/verify", json=req)
    assert res.status_code == 400
    assert "Invalid version" in res.json()["detail"]

def test_defect_correlation_and_accounting():
    res = execute_verification_pipeline("order-service", version="1", methods=["t1", "t2", "t3-g"])
    assert res["status"] == "failed"
    assert res["fault_count"] == 7
    summary = res["summary"]
    defect_analysis = summary["defect_analysis"]
    assert defect_analysis["unique_defects_count"] == 3
    assert defect_analysis["total_finding_instances"] == 7
    clusters = defect_analysis["defect_clusters"]
    assert any("cancelled_orders_cannot_ship" in k for k in clusters)
    assert any("payment_cannot_be_captured_twice" in k for k in clusters)
    assert any("ship_requires_payment" in k for k in clusters)
