from __future__ import annotations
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

def test_static_css_and_js_served():
    res_css = client.get("/css/style.css")
    assert res_css.status_code == 200
    assert "PROVENANCE Verification Platform" in res_css.text

    res_js = client.get("/js/app.js")
    assert res_js.status_code == 200
    assert "WorkstationView" in res_js.text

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
    # clean-reference only has version 1
    res = client.get("/api/product/projects/clean-reference/repair")
    assert res.status_code == 404

def test_project_history_endpoint():
    res = client.get("/api/product/projects/order-service/history")
    assert res.status_code == 200
    assert isinstance(res.json(), list)

def test_frontend_files_integrity_and_metric_separation():
    frontend_dir = ROOT_DIR / "frontend"
    assert (frontend_dir / "index.html").is_file()
    assert (frontend_dir / "css" / "style.css").is_file()
    assert (frontend_dir / "js" / "app.js").is_file()
    assert (frontend_dir / "js" / "api.js").is_file()
    assert (frontend_dir / "js" / "views" / "workstation.js").is_file()
    assert (frontend_dir / "js" / "views" / "projects.js").is_file()
    assert (frontend_dir / "js" / "views" / "research.js").is_file()
    assert (frontend_dir / "js" / "views" / "history.js").is_file()
    assert (frontend_dir / "js" / "views" / "docs.js").is_file()
    assert (frontend_dir / "js" / "views" / "settings.js").is_file()

    # Verify metric separation and exclusion in frontend code
    research_code = (frontend_dir / "js" / "views" / "research.js").read_text(encoding="utf-8")
    assert "80 / 80" in research_code
    assert "20 / 20" in research_code
    assert "Wilson 95% CI" in research_code
    assert "Track A" in research_code
    assert "Track B" in research_code

    workstation_code = (frontend_dir / "js" / "views" / "workstation.js").read_text(encoding="utf-8")
    assert "T2-Enhanced Differential Testing is excluded" in workstation_code
    assert "t1" in workstation_code
    assert "t2" in workstation_code
    assert "t3-g" in workstation_code
    assert "t3-l" in workstation_code
    assert "t2-enhanced" not in workstation_code.lower().split("t2-enhanced differential testing is excluded")[0]
