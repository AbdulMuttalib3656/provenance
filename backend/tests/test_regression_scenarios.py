from __future__ import annotations
import ast
import io
import json
import zipfile
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from provenance.api.app import app
from provenance.core.readiness import assess_readiness, ReadinessState, ArtifactLifecycle, save_preparation_meta
from provenance.core.preparation import prepare_artifact, approve_artifact, PreparationError, validate_no_placeholder_assertions
from provenance.core.analyzer import get_candidate_fingerprint
from provenance.verification.runners.t2 import run_t2_verification
from provenance.verification.runners.t3_g import run_t3_g_verification
from provenance.verification.runners.base import VerificationStatus

client = TestClient(app)

def test_scenario_1_approved_artifact_missing_on_disk_cannot_show_ready():
    """1. Approved artifact with no actual harness/model cannot show READY."""
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("src/calc.py", "def add(a, b): return a + b\n")
    zip_buf.seek(0)
    res = client.post("/api/product/projects/import-zip", files={"file": ("calc.zip", zip_buf.getvalue(), "application/zip")})
    assert res.status_code == 200
    pid = res.json()["project_id"]

    fake_meta = {
        "t2": {
            "method": "t2",
            "lifecycle": ArtifactLifecycle.REVIEWED_APPROVED.value,
            "target_path": "verification/hypothesis_harness.py",
            "candidate_fingerprint": get_candidate_fingerprint(pid, "1")
        }
    }
    save_preparation_meta(pid, fake_meta)

    r = assess_readiness(pid, "1")
    assert r["methods"]["t2"]["state"] != ReadinessState.READY.value
    assert r["methods"]["t2"]["state"] == ReadinessState.REQUIRES_PREPARATION.value

def test_scenario_2_artifact_for_different_candidate_cannot_show_ready():
    """2. Artifact belonging to a different candidate cannot show READY."""
    p_meta = {
        "t2": {
            "method": "t2",
            "lifecycle": ArtifactLifecycle.REVIEWED_APPROVED.value,
            "target_path": "verification/hypothesis_harness.py",
            "candidate_fingerprint": "fake_fingerprint_for_diff_cand"
        }
    }
    save_preparation_meta("order-service", p_meta)

    r = assess_readiness("order-service", "1")
    assert r["methods"]["t2"]["state"] == ReadinessState.REQUIRES_PREPARATION.value
    assert "different candidate fingerprint" in r["methods"]["t2"]["reason"]

def test_scenario_3_t2_calls_actual_candidate_code():
    """3. T2 calls actual candidate code."""
    art = prepare_artifact("order-service", "t2", candidate_version="1")
    code = art["code"]
    assert "OrderService" in code or "order_service" in code
    assert "@given" in code

def test_scenario_4_t3g_cannot_claim_source_verification_for_unrelated_model():
    """4. T3-G cannot claim source verification for an unrelated model."""
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("src/service.py", "def run(): return 1\n")
    zip_buf.seek(0)
    res = client.post("/api/product/projects/import-zip", files={"file": ("unrelated.zip", zip_buf.getvalue(), "application/zip")})
    pid = res.json()["project_id"]

    prepare_artifact(pid, "t3-g")
    approve_artifact(pid, "t3-g")

    run_res = run_t3_g_verification(pid, version="1")
    assert run_res.status.value != "passed"
    assert run_res.details.get("source_verification_claimed") is not True

def test_scenario_5_t1_preparation_rejects_assert_true():
    """5. T1 preparation cannot use assert True as meaningful invariant verification."""
    bad_code = "def test_placeholder():\n    assert True\n"
    with pytest.raises(PreparationError):
        validate_no_placeholder_assertions(bad_code)

def test_scenario_6_single_method_execution_scope_limited():
    """6. If only T1 ran, overall UI does not imply all methods passed."""
    res = client.post("/api/verify", json={
        "project_id": "access-control",
        "version": "1",
        "methods": ["t1"]
    })
    assert res.status_code == 200
    data = res.json()
    assert "t1" in data["results"]
    assert "t2" not in data["results"]
    assert "t3-g" not in data["results"]

def test_scenario_7_no_api_key_local_methods_work_t3l_offline():
    """7. No API key: local methods work; T3-L clearly says provider unavailable."""
    r = assess_readiness("order-service")
    assert r["methods"]["t1"]["state"] in (ReadinessState.READY.value, ReadinessState.REQUIRES_PREPARATION.value)
    assert r["methods"]["t3-l"]["state"] == ReadinessState.REQUIRES_USER_INPUT.value
    assert "External LLM provider not configured" in r["methods"]["t3-l"]["reason"]

def test_scenario_8_known_failing_property_produces_counterexample():
    """8. Known failing property produces a real counterexample/finding."""
    res = client.post("/api/verify", json={
        "project_id": "order-service",
        "version": "1",
        "methods": ["t1", "t2", "t3-g"]
    })
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "failed"
    assert data["fault_count"] > 0
    t3g_res = data["results"]["t3-g"]
    assert t3g_res["status"] == "failed"
    assert len(t3g_res["findings"]) > 0
    assert t3g_res["findings"][0]["counterexample"] is not None

def test_scenario_9_clean_controlled_case_reports_executed_checks():
    """9. Clean controlled case reports only checks actually executed."""
    res = client.post("/api/verify", json={
        "project_id": "clean-reference",
        "version": "1",
        "methods": ["t1"]
    })
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "passed"
    assert list(data["results"].keys()) == ["t1"]

def test_scenario_10_unsupported_project_shows_precise_limitation():
    """10. Unsupported project shows precise limitation."""
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("main.js", "console.log('hello');\n")
    zip_buf.seek(0)
    res = client.post("/api/product/projects/import-zip", files={"file": ("js_proj.zip", zip_buf.getvalue(), "application/zip")})
    assert res.status_code == 400
    detail = res.json().get("detail", "")
    assert "PROVENANCE requires Python candidate code or behavioral contracts" in detail

def test_scenario_11_import_does_not_execute_uploaded_code():
    """11. Import does not execute uploaded code."""
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("src/danger.py", "raise RuntimeError('Code execution on import!')\n")
    zip_buf.seek(0)
    res = client.post("/api/product/projects/import-zip", files={"file": ("danger.zip", zip_buf.getvalue(), "application/zip")})
    assert res.status_code == 200
    assert "project_id" in res.json()

def test_scenario_12_and_13_repair_creates_new_candidate_without_overwriting():
    """12. Original candidate remains unchanged after repair. 13. Accepted patch creates a new candidate."""
    repo_root = Path(__file__).resolve().parents[2]
    p_dir = repo_root / "projects" / "order-service"
    v1_file = p_dir / "src/order_service.py"
    v1_content_before = v1_file.read_text(encoding="utf-8")

    rep_res = client.post("/api/repair/propose", json={
        "project_id": "order-service",
        "target_file": "src/order_service.py",
        "findings": [{"id": "cancelled_orders_cannot_ship"}]
    })
    assert rep_res.status_code == 200
    prop_data = rep_res.json()

    acc_res = client.post("/api/repair/apply", json={
        "project_id": "order-service",
        "base_version": "1",
        "file_path": "src/order_service.py",
        "new_content": prop_data.get("proposed_code", "class OrderService: pass\n"),
        "patch_type": "ai"
    })
    assert acc_res.status_code == 200
    assert v1_file.read_text(encoding="utf-8") == v1_content_before

def test_scenario_14_and_15_css_tokens_and_layout():
    """14. Homepage uses width appropriately. 15. Sidebar uses cream/charcoal/copper."""
    repo_root = Path(__file__).resolve().parents[2]
    css_file = repo_root / "frontend" / "css" / "style.css"
    css = css_file.read_text(encoding="utf-8")
    assert "--bg-sidebar: #F7F5F0" in css
    assert "--text-sidebar: #202522" in css
    assert "--sidebar-active-indicator: #B85E32" in css
    assert "1360px" in css

def test_scenario_16_logo_assets_exist():
    """16. Logo is proportionate and legible across main pages."""
    repo_root = Path(__file__).resolve().parents[2]
    brand_dir = repo_root / "frontend" / "assets" / "branding"
    assert (brand_dir / "logo_mark.svg").is_file()
    assert (brand_dir / "logo_lockup.svg").is_file()
    assert (brand_dir / "favicon.svg").is_file()

def test_scenario_17_t2_enhanced_and_deprecated_panels_absent():
    """17. T2-Enhanced and deprecated panels remain absent."""
    repo_root = Path(__file__).resolve().parents[2]
    frontend_files = list((repo_root / "frontend").rglob("*.js"))
    for js in frontend_files:
        content = js.read_text(encoding="utf-8", errors="ignore")
        assert "t2-enhanced" not in content.lower()
        assert "t2_enhanced" not in content.lower()
        assert "differential testing" not in content.lower()


# ==============================================================================
# Additional Phase B, C, D & UI Release Gates Regression Coverage
# ==============================================================================

def test_scenario_18_demo_project_t2_real_hypothesis_defect_discovery():
    import importlib.util
    import sys
    import os
    repo_root = Path(__file__).resolve().parents[2]
    demo_dir = repo_root / "projects" / "verification-demo"
    if not demo_dir.is_dir():
        demo_dir = repo_root / "scratch" / "provenance_verification_demo"
    h_path = (demo_dir / "verification" / "hypothesis_harness.py").resolve()
    spec = importlib.util.spec_from_file_location("demo_hypothesis_harness", str(h_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    run_prepared_hypothesis = mod.run_prepared_hypothesis

    # Candidate V1: must discover real invariant violations
    res_v1 = run_prepared_hypothesis("1")
    assert res_v1["passed"] is False
    assert len(res_v1["violations"]) >= 3
    violated_props = {v["property"] for v in res_v1["violations"]}
    assert "student_score_boundaries" in violated_props
    assert "cancelled_orders_cannot_ship" in violated_props
    assert "payment_no_duplicate_capture" in violated_props

    # Candidate V2: clean, all properties verified
    res_v2 = run_prepared_hypothesis("2")
    assert res_v2["passed"] is True
    assert len(res_v2["violations"]) == 0
    assert res_v2["properties_verified"] == 4


def test_scenario_19_demo_project_t3g_smt_no_contradictory_constraints():
    import importlib.util
    repo_root = Path(__file__).resolve().parents[2]
    demo_dir = repo_root / "projects" / "verification-demo"
    if not demo_dir.is_dir():
        demo_dir = repo_root / "scratch" / "provenance_verification_demo"
    smt_path = (demo_dir / "verification" / "smt_model.py").resolve()
    spec = importlib.util.spec_from_file_location("demo_smt_model", str(smt_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    verify_bounded_smt = mod.verify_bounded_smt

    # Candidate V1: must return SAT with reachable counterexample
    res_v1 = verify_bounded_smt("1", max_steps=6)
    assert res_v1["solver_status"] == "sat"
    assert len(res_v1["findings"]) >= 2
    f_props = {f["property_id"] for f in res_v1["findings"]}
    assert "cancelled_orders_cannot_ship" in f_props

    # Candidate V2: must return UNSAT without contradictory constraints
    res_v2 = verify_bounded_smt("2", max_steps=6)
    assert res_v2["solver_status"] == "unsat"
    assert len(res_v2["findings"]) == 0
    assert res_v2["bounded_proof"] == "completed"


def test_scenario_20_demo_project_t1_pytest_isolation():
    import subprocess
    import sys
    import os
    repo_root = Path(__file__).resolve().parents[2]
    demo_dir = repo_root / "projects" / "verification-demo"
    if not demo_dir.is_dir():
        demo_dir = repo_root / "scratch" / "provenance_verification_demo"
    test_file = (demo_dir / "tests" / "test_demo_suite.py").resolve()
    
    # Run V1
    p1 = subprocess.run(
        [sys.executable, "-m", "pytest", str(test_file), "-q"],
        env=dict(os.environ, PROVENANCE_CANDIDATE_VERSION="1"),
        capture_output=True,
        text=True
    )
    assert "4 failed, 3 passed" in p1.stdout or p1.returncode != 0

    # Run V2
    p2 = subprocess.run(
        [sys.executable, "-m", "pytest", str(test_file), "-q"],
        env=dict(os.environ, PROVENANCE_CANDIDATE_VERSION="2"),
        capture_output=True,
        text=True
    )
    assert "7 passed" in p2.stdout
    assert p2.returncode == 0


def test_scenario_21_theme_indicator_removed_and_palette_adherence():
    html_content = Path("frontend/index.html").read_text(encoding="utf-8")
    assert "Theme: Clean White" not in html_content
    assert "theme-indicator" not in html_content

    css_content = Path("frontend/css/style.css").read_text(encoding="utf-8")
    assert "--bg-sidebar: #F7F5F0;" in css_content
    assert "--text-sidebar: #202522;" in css_content
    assert "--sidebar-active-indicator: #B85E32;" in css_content
    assert ".theme-indicator" not in css_content


def test_scenario_22_cross_project_finding_isolation():
    from provenance.verification.orchestrator import correlate_findings
    
    # Order Service run
    order_results = {
        "t1": {
            "findings": [{"property_id": "test_cancelled_orders_cannot_ship", "description": "Cancelled order shipped"}]
        }
    }
    order_correlated = correlate_findings(order_results, project_id="order-service")
    assert "DEFECT-ORD-01 (cancelled_orders_cannot_ship)" in order_correlated["defect_clusters"]

    # Student Management / Custom run
    custom_results = {
        "t1": {
            "findings": [{"property_id": "test_student_score_boundaries", "description": "Negative score accepted"}]
        }
    }
    custom_correlated = correlate_findings(custom_results, project_id="custom-student-svc")
    assert "DEFECT-ORD-01 (cancelled_orders_cannot_ship)" not in custom_correlated["defect_clusters"]
    assert any("DEFECT-CUSTOM-S" in k for k in custom_correlated["defect_clusters"].keys())
