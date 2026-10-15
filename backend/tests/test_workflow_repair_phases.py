from __future__ import annotations
import io
import json
import zipfile
import pytest
from starlette.testclient import TestClient
from provenance.api.app import app
from provenance.config import ROOT_DIR
from provenance.core.projects import get_project, get_project_file, get_project_dir

client = TestClient(app)

def test_zip_import_complex_archive_with_scripts_and_nested_paths():
    """
    Reproduces user-reported ZIP failure (e.g. PHASETRACE_READY.zip) with shell scripts,
    nested directories, and >150 files. Must succeed without false binary rejections.
    """
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("provenance.yaml", "name: MultiFile Service\nversion: '1'\n")
        zf.writestr("scripts/run_smoke.sh", "#!/bin/bash\necho smoke\n")
        zf.writestr("scripts/setup.bat", "@echo off\necho setup\n")
        zf.writestr("src/app.py", "def start():\n    return 42\n")
        zf.writestr("tests/test_app.py", "from src.app import start\ndef test_start():\n    assert start() == 42\n")
        # Add 160 harmless small files to verify >150 file limit
        for i in range(160):
            zf.writestr(f"docs/nested/file_{i}.md", f"# Doc {i}\nContent here.\n")
    zip_buf.seek(0)

    files = {"file": ("complex_project.zip", zip_buf.getvalue(), "application/zip")}
    res = client.post("/api/product/projects/import-zip", files=files)
    assert res.status_code == 200, f"Failed with: {res.text}"
    data = res.json()
    assert data["file_count"] >= 164
    assert "project_id" in data
    pid = data["project_id"]

    # Verify project is registered and inspectable
    proj = get_project(pid)
    assert proj is not None
    assert proj["type"] == "imported"
    assert len(proj["tests"]) >= 1
    assert proj["verification_supported"] is True
    assert proj["supported_methods"]["t1"]["supported"] is True

def test_custom_project_real_t1_execution_and_persistence():
    """
    Tests genuine execution of T1 against an imported custom project with real tests.
    Must execute pytest in isolated subprocess and record authentic run.
    """
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("provenance.yaml", "name: Calc Service\nversion: '1'\n")
        zf.writestr("src/calc.py", "def add(a, b):\n    return a + b\n")
        zf.writestr("tests/test_calc.py", "from src.calc import add\ndef test_add():\n    assert add(2, 3) == 5\n")
    zip_buf.seek(0)

    files = {"file": ("calc_service.zip", zip_buf.getvalue(), "application/zip")}
    import_res = client.post("/api/product/projects/import-zip", files=files)
    assert import_res.status_code == 200
    pid = import_res.json()["project_id"]

    # Execute verification
    verify_res = client.post("/api/verify", json={
        "project_id": pid,
        "version": "1",
        "candidate_version": "1",
        "methods": ["t1"]
    })
    assert verify_res.status_code == 200
    v_data = verify_res.json()
    assert v_data["status"] == "passed"
    assert v_data["fault_count"] == 0
    run_id = v_data["run_id"]
    assert run_id.startswith("run-")

    # Verify run is persisted in SQLite DB
    history_res = client.get(f"/api/runs?project_id={pid}")
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history) >= 1
    assert any(h["run_id"] == run_id for h in history)

def test_ai_repair_unconfigured_honest_disclosure():
    """
    When no LLM provider key is configured, /api/repair/propose must honestly disclose
    that no AI patch was generated and offer manual code editing.
    """
    res = client.post("/api/repair/propose", json={
        "project_id": "order-service",
        "candidate_id": "order-service-v1",
        "finding_id": "T1-001"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["provider_configured"] is False
    assert "requires a configured llm provider" in data["message"].lower()
    assert data["can_manual_edit"] is True
    assert "src/order_service.py" in data["original_file"]
    assert "class OrderService:" in data["original_content"]

def test_reference_candidate_v2_explicitly_labeled_not_ai():
    """
    Ensure benchmark reference candidate V2 is explicitly labeled as a baseline control
    and is_ai_generated is strictly False.
    """
    res = client.get("/api/product/projects/order-service/reference-diff")
    assert res.status_code == 200
    data = res.json()
    assert data["is_ai_generated"] is False
    assert "Benchmark Control" in data["label"]
    assert "diff" in data

def test_candidate_creation_preserves_base_version_and_records_runs():
    """
    Manual code edit or patch application creates Candidate V2 while preserving V1 untouched.
    Re-verifying Candidate V2 creates an independent, distinct run in history.
    """
    # 1. Create candidate via apply
    apply_res = client.post("/api/repair/apply", json={
        "project_id": "order-service",
        "candidate_id": "order-service-v1",
        "base_version": "1",
        "file_path": "src/order_service.py",
        "new_content": "# Test Candidate Content V3\nclass OrderService:\n    pass\n",
        "patch_type": "manual"
    })
    assert apply_res.status_code == 200
    app_data = apply_res.json()
    assert app_data["success"] is True
    new_ver = app_data["new_version"]

    # Verify original V1 file is untouched
    v1_file = get_project_file("order-service", "src/order_service.py")
    assert v1_file is not None
    assert "FAULTY implementation (V1)" in v1_file["content"]
