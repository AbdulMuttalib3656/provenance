from __future__ import annotations
import os
import sys
import tempfile
from pathlib import Path
import pytest
from starlette.testclient import TestClient

from provenance.config import get_settings, ROOT_DIR
from provenance.storage.db import (
    init_db,
    set_meta,
    get_meta,
    record_run,
    get_run,
    list_runs,
    connect,
)
from provenance.security.sandbox import (
    validate_safe_path,
    run_isolated_command,
    sanitize_environment,
    SecurityViolationError,
    SENSITIVE_ENV_VARS,
)
from provenance.verification import (
    ACTIVE_METHODS,
    METHOD_LABELS,
    is_active_method,
    get_active_methods,
)
from provenance.core.contracts import load_contract, Contract
from provenance.core.projects import (
    list_projects,
    get_project,
    get_project_file,
    DEMO_PROJECTS,
)
from provenance.api.app import app

client = TestClient(app)

# ==============================================================================
# 1. Configuration & Root Lookup Tests
# ==============================================================================

def test_settings_and_root_dir():
    s = get_settings()
    assert s.env in ["development", "production", "test"]
    assert s.host is not None
    assert isinstance(s.port, int)
    assert s.max_execution_timeout_s > 0
    assert ROOT_DIR.is_dir()
    assert (ROOT_DIR / "pyproject.toml").is_file(), "ROOT_DIR must contain pyproject.toml"

# ==============================================================================
# 2. SQLite Persistence Tests
# ==============================================================================

def test_sqlite_persistence_lifecycle():
    with tempfile.TemporaryDirectory() as td:
        test_db = Path(td) / "test_persistence.db"
        init_db(test_db)
        assert test_db.is_file()

        # Metadata table operations
        set_meta("system.version", "1.0.0", path=test_db)
        assert get_meta("system.version", path=test_db) == "1.0.0"

        # Update metadata (upsert)
        set_meta("system.version", "1.0.1", path=test_db)
        assert get_meta("system.version", path=test_db) == "1.0.1"

        # Verification runs operations
        record_run(
            run_id="run-order-001",
            project_id="order-service",
            version="1",
            status="completed",
            methods=["t1", "t2"],
            fault_count=1,
            summary={"passed_methods": ["t1"], "failed_methods": ["t2"]},
            path=test_db,
        )

        run = get_run("run-order-001", path=test_db)
        assert run is not None
        assert run["run_id"] == "run-order-001"
        assert run["project_id"] == "order-service"
        assert run["version"] == "1"
        assert run["status"] == "completed"
        assert run["fault_count"] == 1
        assert run["methods"] == ["t1", "t2"]
        assert run["summary"]["failed_methods"] == ["t2"]

        # List runs filtering
        runs = list_runs(project_id="order-service", path=test_db)
        assert len(runs) == 1
        assert runs[0]["run_id"] == "run-order-001"

        empty_runs = list_runs(project_id="non-existent", path=test_db)
        assert len(empty_runs) == 0

# ==============================================================================
# 3. Project Management & Contract Loading Tests
# ==============================================================================

def test_demo_projects_registered():
    assert "order-service" in DEMO_PROJECTS
    assert "access-control" in DEMO_PROJECTS
    assert "clean-reference" in DEMO_PROJECTS

def test_list_and_get_projects():
    projects = list_projects()
    assert len(projects) >= 3
    p_ids = [p["project_id"] for p in projects]
    assert "order-service" in p_ids
    assert "access-control" in p_ids
    assert "clean-reference" in p_ids

    # Inspect order-service details
    order_proj = get_project("order-service")
    assert order_proj is not None
    assert order_proj["name"] == "Order & Payment Service"
    assert "1" in order_proj["versions"]
    assert "2" in order_proj["versions"]
    assert order_proj["contract"] is not None
    assert len(order_proj["contract"]["invariants"]) > 0

def test_contract_loading():
    order_contract_path = ROOT_DIR / "projects" / "order-service" / "provenance.yaml"
    contract = load_contract(order_contract_path)
    assert contract is not None
    assert len(contract.invariants) >= 2
    inv_ids = [inv.id for inv in contract.invariants]
    assert "cancelled_orders_cannot_ship" in inv_ids
    assert "payment_cannot_be_captured_twice" in inv_ids

    # Invalid contract path
    assert load_contract("non-existent-path/provenance.yaml") is None

def test_get_project_file():
    code_file = get_project_file("order-service", "src/order_service.py")
    assert code_file is not None
    assert "class OrderService" in code_file["content"]
    assert code_file["size"] > 0

    # Non-existent file
    assert get_project_file("order-service", "src/not_found.py") is None

# ==============================================================================
# 4. Security Sandbox & Isolation Tests
# ==============================================================================

def test_validate_safe_path_valid():
    base = ROOT_DIR / "projects" / "order-service"
    valid_path = validate_safe_path("src/order_service.py", base)
    assert valid_path.is_file()

def test_validate_safe_path_traversal_blocked():
    base = ROOT_DIR / "projects" / "order-service"
    with pytest.raises(SecurityViolationError):
        validate_safe_path("../access-control/src/access_control.py", base)

    with pytest.raises(SecurityViolationError):
        validate_safe_path("../../pyproject.toml", base)

def test_validate_safe_path_null_byte_blocked():
    base = ROOT_DIR / "projects" / "order-service"
    with pytest.raises(SecurityViolationError):
        validate_safe_path("src/order_service.py\0.txt", base)

def test_sanitize_environment():
    dirty_env = {
        "PATH": "C:\\fake\\path",
        "GROQ_API_KEY": "gsk_secret123",
        "OPENAI_API_KEY": "sk_secret456",
        "CUSTOM_VAR": "safe_value",
    }
    clean = sanitize_environment(dirty_env)
    assert "GROQ_API_KEY" not in clean
    assert "OPENAI_API_KEY" not in clean
    assert clean["CUSTOM_VAR"] == "safe_value"
    assert clean["PATH"] == "C:\\fake\\path"

def test_run_isolated_command_execution():
    base = ROOT_DIR / "projects" / "order-service"
    # Execute a real python command in the isolated subprocess
    cmd = [sys.executable, "-c", "import sys; print('SANDBOX_OK')"]
    proc = run_isolated_command(cmd, cwd=base, timeout_s=10)
    assert proc.returncode == 0
    assert "SANDBOX_OK" in proc.stdout.strip()

def test_run_isolated_command_env_isolation():
    base = ROOT_DIR / "projects" / "order-service"
    # Verify child process does not receive GROQ_API_KEY even if set in host
    os.environ["GROQ_API_KEY"] = "host_secret_key"
    try:
        cmd = [sys.executable, "-c", "import os; print(os.getenv('GROQ_API_KEY', 'NONE'))"]
        proc = run_isolated_command(cmd, cwd=base, timeout_s=10)
        assert proc.stdout.strip() == "NONE"
    finally:
        os.environ.pop("GROQ_API_KEY", None)

def test_run_isolated_command_timeout():
    base = ROOT_DIR / "projects" / "order-service"
    # Command that sleeps longer than timeout_s should be terminated
    cmd = [sys.executable, "-c", "import time; time.sleep(3)"]
    with pytest.raises(TimeoutError):
        run_isolated_command(cmd, cwd=base, timeout_s=1)

def test_run_isolated_command_invalid_cwd():
    with pytest.raises(SecurityViolationError):
        run_isolated_command([sys.executable, "-c", "print(1)"], cwd="non_existent_directory_123")

# ==============================================================================
# 5. Requirement 3: Absolute Exclusion of T2-Enhanced Tests
# ==============================================================================

def test_t2_enhanced_strictly_absent_from_registries():
    # 1. Check ACTIVE_METHODS registry
    assert "t2-enhanced" not in ACTIVE_METHODS
    assert "t2_enhanced" not in ACTIVE_METHODS
    assert "t2e" not in ACTIVE_METHODS
    assert ACTIVE_METHODS == ["t1", "t2", "t3-g", "t3-l"]

    # 2. Check METHOD_LABELS
    assert "t2-enhanced" not in METHOD_LABELS
    assert "t2_enhanced" not in METHOD_LABELS

    # 3. Check is_active_method predicate
    assert not is_active_method("t2-enhanced")
    assert not is_active_method("t2_enhanced")
    assert not is_active_method("T2-Enhanced")
    assert not is_active_method("T2_ENHANCED")

    # 4. Check get_active_methods helper
    active = get_active_methods()
    assert "t2-enhanced" not in active
    assert "t2_enhanced" not in active

def test_t2_enhanced_absent_from_filesystem():
    verification_pkg = ROOT_DIR / "backend" / "src" / "provenance" / "verification"
    assert verification_pkg.is_dir()
    forbidden_files = list(verification_pkg.glob("*t2_enhanced*")) + list(verification_pkg.glob("*t2-enhanced*"))
    assert len(forbidden_files) == 0, f"Forbidden T2-Enhanced files found: {forbidden_files}"

def test_t2_enhanced_absent_from_api_config():
    response = client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    active_methods = data.get("active_methods", [])
    assert "t2-enhanced" not in active_methods
    assert "t2_enhanced" not in active_methods
    assert "T2-Enhanced" not in active_methods
    assert active_methods == ["t1", "t2", "t3-g", "t3-l"]

# ==============================================================================
# 6. API Endpoint Tests
# ==============================================================================

def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["platform"] == "PROVENANCE"

def test_api_projects():
    res = client.get("/api/product/projects")
    assert res.status_code == 200
    projects = res.json()
    assert len(projects) >= 3

def test_api_project_detail():
    res = client.get("/api/product/projects/order-service")
    assert res.status_code == 200
    data = res.json()
    assert data["project_id"] == "order-service"

def test_api_project_not_found():
    res = client.get("/api/product/projects/non-existent-proj")
    assert res.status_code == 404

def test_api_project_file():
    res = client.get("/api/product/projects/order-service/files/src/order_service.py")
    assert res.status_code == 200
    data = res.json()
    assert "content" in data
    assert "class OrderService" in data["content"]

def test_api_project_file_traversal_blocked():
    # Attempt path traversal via API
    res = client.get("/api/product/projects/order-service/files/../../pyproject.toml")
    assert res.status_code in [400, 404]
