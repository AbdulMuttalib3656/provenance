from __future__ import annotations
import json
from pathlib import Path
from starlette.testclient import TestClient
from provenance.api.app import app
from provenance.config import ROOT_DIR

client = TestClient(app)

def test_static_html_served_at_root():
    res = client.get("/")
    assert res.status_code == 200
    assert "PROVENANCE" in res.text
    assert "Workstation" in res.text
    assert "Projects" in res.text
    assert "Research Lab" in res.text
    assert "Verification History" in res.text
    assert "Documentation" in res.text
    assert "Settings" in res.text

def test_all_required_routes_loading_correctly():
    endpoints = [
        ("/", 200),
        ("/api/health", 200),
        ("/api/product/projects", 200),
        ("/api/product/projects/order-service/repair", 200),
        ("/api/product/projects/order-service/history", 200),
        ("/api/runs", 200),
        ("/api/research/stats", 200),
        ("/api/research/tasks", 200),
        ("/api/research/experiments", 200),
    ]
    for path, expected_status in endpoints:
        res = client.get(path)
        assert res.status_code == expected_status, f"Route {path} returned {res.status_code}"

def test_static_css_and_js_served():
    res_css = client.get("/css/style.css")
    assert res_css.status_code == 200
    assert "PROVENANCE Verification Platform" in res_css.text

    res_js = client.get("/js/app.js")
    assert res_js.status_code == 200
    assert "WorkstationView" in res_js.text

def test_t2_enhanced_strictly_absent_from_all_frontend_files():
    """
    T2-Enhanced Differential Testing must NOT appear anywhere in the user-visible frontend.
    No badges, no method options, no exclusion notices, no tooltips, no docs.
    """
    frontend_dir = ROOT_DIR / "frontend"
    frontend_files = [
        frontend_dir / "index.html",
        frontend_dir / "css" / "style.css",
        frontend_dir / "js" / "app.js",
        frontend_dir / "js" / "api.js",
        frontend_dir / "js" / "views" / "workstation.js",
        frontend_dir / "js" / "views" / "projects.js",
        frontend_dir / "js" / "views" / "research.js",
        frontend_dir / "js" / "views" / "history.js",
        frontend_dir / "js" / "views" / "docs.js",
        frontend_dir / "js" / "views" / "settings.js",
    ]

    for filepath in frontend_files:
        assert filepath.is_file(), f"Missing frontend file: {filepath}"
        content = filepath.read_text(encoding="utf-8").lower()
        assert "t2-enhanced" not in content, f"Found 't2-enhanced' in {filepath.name}"
        assert "t2_enhanced" not in content, f"Found 't2_enhanced' in {filepath.name}"
        assert "t2 enhanced" not in content, f"Found 't2 enhanced' in {filepath.name}"

def test_project_repair_diff_endpoint():
    res = client.get("/api/product/projects/order-service/repair")
    assert res.status_code == 200
    data = res.json()
    assert data["project_id"] == "order-service"
    assert data["original_version"] == "1"
    assert data["proposed_version"] == "2"
    assert data["verification_status"] == "unverified"
    assert "diff" in data
    assert "--- a/src/order_service.py" in data["diff"]
    assert "+++ b/src/order_service_v2.py" in data["diff"]

def test_project_repair_unsupported_project():
    res = client.get("/api/product/projects/clean-reference/repair")
    assert res.status_code == 404

def test_project_history_endpoint():
    res = client.get("/api/product/projects/order-service/history")
    assert res.status_code == 200
    assert isinstance(res.json(), list)

def test_runs_data_presentation_and_human_readable_methods():
    res = client.get("/api/runs")
    assert res.status_code == 200
    runs = res.json()
    assert isinstance(runs, list)
    valid_statuses = ["passed", "failed", "error", "timeout", "inconclusive", "unsupported", "completed_with_notices"]
    for run in runs:
        run_id = run.get("run_id") or run.get("id")
        assert run_id, "Run missing valid ID"
        assert run_id != "undefined"

        ts = run.get("timestamp") or run.get("created_at")
        assert ts, f"Run {run_id} missing timestamp"
        assert ts != "?"

        methods = run.get("methods", [])
        if isinstance(methods, list):
            for m in methods:
                assert not str(m).isdigit(), f"Run {run_id} has numeric method ID: {m}"
                assert m in ["t1", "t2", "t3-g", "t3-l", "oracle"]

        status = run.get("status")
        assert status in valid_statuses, f"Unexpected status: {status}"
        if status == "passed":
            faults = run.get("faults_count", run.get("fault_count", 0))
            assert faults == 0

def test_experiments_data_presentation_integrity():
    res = client.get("/api/research/experiments")
    assert res.status_code == 200
    experiments = res.json()
    assert isinstance(experiments, list)
    for exp in experiments:
        exp_id = exp.get("experiment_id") or exp.get("id")
        assert exp_id, "Experiment missing experiment_id"
        assert exp_id != "undefined"
        assert exp.get("status") in ["completed", "failed", "running"]

        metrics = exp.get("metrics", {})
        if metrics.get("mutant_denominator") is not None:
            assert metrics["mutant_denominator"] > 0
            assert metrics.get("mutants_detected") is not None
            assert 0 <= metrics["mutants_detected"] <= metrics["mutant_denominator"]

def test_oracle_metrics_separated_from_active_methods():
    res = client.get("/api/research/stats")
    assert res.status_code == 200
    data = res.json()
    assert "total_mutants" in data
    assert data["total_mutants"] == 80
    assert "clean_controls_count" in data
    assert data["clean_controls_count"] == 20

    # Ensure frontend research view separates oracle benchmark results
    research_code = (ROOT_DIR / "frontend" / "js" / "views" / "research.js").read_text(encoding="utf-8")
    assert "Independent Oracle Detection" in research_code
    assert "Verification Method Breakdown" in research_code

def test_workstation_candidate_v1_and_v2_execution_and_persistence():
    # 1. Verify V1
    req_v1 = {
        "project_id": "order-service",
        "version": "1",
        "candidate_version": "1",
        "methods": ["t1", "t2", "t3-g"]
    }
    res_v1 = client.post("/api/verify", json=req_v1)
    assert res_v1.status_code == 200
    data_v1 = res_v1.json()
    assert data_v1["status"] == "failed"
    assert data_v1["fault_count"] == 7
    run_id_v1 = data_v1["run_id"]
    assert run_id_v1

    # 2. Inspect repair diff
    res_repair = client.get("/api/product/projects/order-service/repair")
    assert res_repair.status_code == 200
    assert "order_service_v2.py" in res_repair.json()["diff"]

    # 3. Verify V2
    req_v2 = {
        "project_id": "order-service",
        "version": "2",
        "candidate_version": "2",
        "methods": ["t1", "t2", "t3-g"]
    }
    res_v2 = client.post("/api/verify", json=req_v2)
    assert res_v2.status_code == 200
    data_v2 = res_v2.json()
    assert data_v2["status"] == "passed"
    assert data_v2["fault_count"] == 0
    run_id_v2 = data_v2["run_id"]
    assert run_id_v2
    assert run_id_v1 != run_id_v2

    # 4. Check persistence
    res_history = client.get("/api/product/projects/order-service/history")
    assert res_history.status_code == 200
    history = res_history.json()
    history_ids = [h.get("run_id") or h.get("id") for h in history]
    assert run_id_v1 in history_ids
    assert run_id_v2 in history_ids
