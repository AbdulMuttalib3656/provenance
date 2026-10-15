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


import io
import zipfile

def test_homepage_layout_structure_and_navigation():
    """
    Objective 1: Homepage layout structure, full-width styling, top horizontal navigation,
    and exact approved headline 'Verify what AI builds. Trust what you ship.'
    """
    home_file = ROOT_DIR / "frontend" / "js" / "views" / "home.js"
    assert home_file.is_file()
    home_code = home_file.read_text(encoding="utf-8")
    assert "Verify what AI builds. Trust what you ship." in home_code
    assert 'href="#start-verifying"' in home_code
    assert 'href="#workstation"' in home_code
    assert 'href="#projects"' in home_code
    assert 'href="#research-lab"' in home_code
    assert 'href="#history"' in home_code
    assert 'href="#docs"' in home_code

    css_file = ROOT_DIR / "frontend" / "css" / "style.css"
    css_code = css_file.read_text(encoding="utf-8")
    assert "body.is-landing-mode .sidebar" in css_code
    assert "display: none !important" in css_code
    assert "width: 100% !important" in css_code

    index_file = ROOT_DIR / "frontend" / "index.html"
    index_code = index_file.read_text(encoding="utf-8")
    assert 'id="view-start-verifying"' in index_code
    assert 'id="view-home"' in index_code

def test_zip_import_traversal_rejection():
    """
    Objective 2: ZIP traversal protection rejecting parent directory traversal.
    """
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("../../etc/passwd", "root:x:0:0:::")
        zf.writestr("valid.py", "x = 1")
    zip_buf.seek(0)

    files = {"file": ("malicious_traversal.zip", zip_buf.getvalue(), "application/zip")}
    res = client.post("/api/product/projects/import-zip", files=files)
    assert res.status_code == 400
    assert "traversal" in res.json()["detail"].lower()

def test_zip_import_absolute_path_rejection():
    """
    Objective 2: Reject absolute paths in ZIP archive entries.
    """
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("/root/secret.txt", "secret")
    zip_buf.seek(0)

    files = {"file": ("malicious_absolute.zip", zip_buf.getvalue(), "application/zip")}
    res = client.post("/api/product/projects/import-zip", files=files)
    assert res.status_code == 400
    assert "absolute path" in res.json()["detail"].lower() or "traversal" in res.json()["detail"].lower()

def test_zip_import_disallowed_extension_rejection():
    """
    Objective 2: Reject prohibited executable and binary file types according to explicit policy.
    """
    for bad_ext in [".exe", ".dll", ".so", ".bin"]:
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"payload{bad_ext}", "binary-code")
        zip_buf.seek(0)

        files = {"file": (f"test_disallowed{bad_ext}.zip", zip_buf.getvalue(), "application/zip")}
        res = client.post("/api/product/projects/import-zip", files=files)
        assert res.status_code == 400
        assert "forbidden" in res.json()["detail"].lower() or "disallowed" in res.json()["detail"].lower()

def test_zip_import_valid_and_inspectable():
    """
    Objective 2 & 3: Valid ZIP import extracts into isolated project workspace and allows source inspection.
    """
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("provenance.yaml", "name: Imported Custom Service\nversion: '1'\n")
        zf.writestr("src/service.py", "def process():\n    return True\n")
        zf.writestr("tests/test_service.py", "def test_process():\n    assert True\n")
    zip_buf.seek(0)

    files = {"file": ("custom_project.zip", zip_buf.getvalue(), "application/zip")}
    res = client.post("/api/product/projects/import-zip", files=files)
    assert res.status_code == 200
    data = res.json()
    assert "project_id" in data
    assert data["file_count"] >= 3
    assert "t1" in data["support_notice"].lower() or "isolated workspace" in data["support_notice"].lower()

    imported_id = data["project_id"]

    # Source code inspection via API
    file_res = client.get(f"/api/product/projects/{imported_id}/file?path=src/service.py")
    assert file_res.status_code == 200
    file_data = file_res.json()
    assert "def process():" in file_data["content"]

def test_zip_imported_project_verification_honest_unsupported_disclosure():
    """
    Objective 2 & 4: Do not fake successful verification for custom imported projects.
    Honest, clear disclosure when verification is attempted.
    """
    # 1. Create and import
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("provenance.yaml", "name: Demo Imported\nversion: '1'\n")
        zf.writestr("code.py", "print('hello')\n")
    zip_buf.seek(0)

    files = {"file": ("honest_disclosure.zip", zip_buf.getvalue(), "application/zip")}
    res = client.post("/api/product/projects/import-zip", files=files)
    assert res.status_code == 200
    pid = res.json()["project_id"]

    # 2. Attempt verification
    verify_res = client.post("/api/verify", json={
        "project_id": pid,
        "version": "1",
        "candidate_version": "1",
        "methods": ["t1", "t2", "t3-g"]
    })
    # Must reject with 400 and honest message - NOT fake success
    assert verify_res.status_code == 400
    err_detail = verify_res.json()["detail"]
    assert "not yet supported" in err_detail.lower()
    assert "harness synthesis" in err_detail.lower() or "in development" in err_detail.lower()

def test_source_code_viewer_zero_line_gap_format():
    """
    Objective 3: Verify workstation code viewer renders tight inline HTML without extra template newlines,
    and CSS has white-space: normal on code-body and pre on code-line-text.
    """
    ws_file = ROOT_DIR / "frontend" / "js" / "views" / "workstation.js"
    ws_code = ws_file.read_text(encoding="utf-8")
    assert "renderCodeContent" in ws_code
    # Ensure inline concatenation without multiline spacing
    assert "return '<div class=\"code-line ' +" in ws_code

    css_file = ROOT_DIR / "frontend" / "css" / "style.css"
    css_code = css_file.read_text(encoding="utf-8")
    assert ".code-line {" in css_code
    assert "line-height: 18px;" in css_code
