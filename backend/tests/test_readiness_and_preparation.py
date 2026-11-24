import io
import zipfile
import pytest
from fastapi.testclient import TestClient
from provenance.api.app import app
from provenance.core.analyzer import analyze_project
from provenance.core.readiness import assess_readiness, ReadinessState, ArtifactLifecycle
from provenance.core.preparation import prepare_artifact, approve_artifact

client = TestClient(app)

def test_analyze_demo_project():
    res = analyze_project("order-service")
    assert res["project_id"] == "order-service"
    assert res["primary_language"] == "Python"
    assert res["total_files"] >= 5
    assert len(res["discovered_tests"]) >= 1
    assert res["has_t2_harness"] is True
    assert res["has_t3g_model"] is True
    assert res["contract_detected"] is True
    assert len(res["invariants"]) >= 1
    assert res["capabilities"]["execution_supported"] is True

def test_readiness_demo_project():
    r = assess_readiness("order-service")
    assert r["project_id"] == "order-service"
    assert r["methods"]["t1"]["state"] == ReadinessState.READY.value
    assert r["methods"]["t2"]["state"] == ReadinessState.READY.value
    assert r["methods"]["t3-g"]["state"] == ReadinessState.READY.value
    assert r["summary"]["ready_count"] >= 3

def test_custom_project_preparation_and_approval_lifecycle():
    # 1. Create a clean custom project ZIP without test files
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("provenance.yaml", """name: Custom Token Service
version: '1'
invariants:
  - id: token_expiry
    description: Expired tokens cannot be refreshed
    expected: false
""")
        zf.writestr("src/token_service.py", """class TokenService:
    def __init__(self):
        self.tokens = {}

    def is_valid(self, token_id):
        return token_id in self.tokens
""")
    zip_buf.seek(0)

    # Import project
    res = client.post("/api/product/projects/import-zip", files={"file": ("token_service.zip", zip_buf.getvalue(), "application/zip")})
    assert res.status_code == 200
    pid = res.json()["project_id"]

    # 2. Check initial readiness: T1 requires preparation
    readiness_res = client.get(f"/api/product/projects/{pid}/readiness")
    assert readiness_res.status_code == 200
    r_data = readiness_res.json()
    assert r_data["methods"]["t1"]["state"] == ReadinessState.REQUIRES_PREPARATION.value
    assert r_data["methods"]["t1"]["lifecycle"] == ArtifactLifecycle.NOT_STARTED.value

    # 3. Request preparation of T1 test artifact
    prep_res = client.post(f"/api/product/projects/{pid}/prepare", json={"method": "t1"})
    assert prep_res.status_code == 200
    p_data = prep_res.json()
    assert p_data["method"] == "t1"
    assert p_data["lifecycle"] == ArtifactLifecycle.STRUCTURALLY_VALIDATED.value
    assert "test_invariant_token_expiry" in p_data["code"]
    assert p_data["validation"]["syntax"] == "PASSED"

    # 4. Approve artifact
    approve_res = client.post(f"/api/product/projects/{pid}/approve-artifact", json={"method": "t1"})
    assert approve_res.status_code == 200
    a_data = approve_res.json()
    assert a_data["status"] == "APPROVED"
    assert a_data["lifecycle"] == ArtifactLifecycle.REVIEWED_APPROVED.value
    assert a_data["readiness"]["methods"]["t1"]["state"] == ReadinessState.READY.value

    # 5. Execute verification: the unedited scaffold skips every invariant test,
    #    so T1 must report unsupported rather than a pass nobody earned.
    verify_res = client.post("/api/verify", json={
        "project_id": pid,
        "version": "1",
        "candidate_version": "1",
        "methods": ["t1"]
    })
    assert verify_res.status_code == 200
    v_data = verify_res.json()
    assert "t1" in v_data["results"]
    assert v_data["results"]["t1"]["status"] == "unsupported"
    assert v_data["status"] != "passed"

def test_t2_and_t3g_preparation_and_approval():
    # Create project with source
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("src/service.py", "def compute(x): return x * 2\n")
    zip_buf.seek(0)

    res = client.post("/api/product/projects/import-zip", files={"file": ("service.zip", zip_buf.getvalue(), "application/zip")})
    assert res.status_code == 200
    pid = res.json()["project_id"]

    # Prepare T2
    p2 = client.post(f"/api/product/projects/{pid}/prepare", json={"method": "t2"})
    assert p2.status_code == 200
    assert p2.json()["method"] == "t2"
    assert "hypothesis" in p2.json()["code"]

    # Approve T2
    a2 = client.post(f"/api/product/projects/{pid}/approve-artifact", json={"method": "t2"})
    assert a2.status_code == 200
    assert a2.json()["readiness"]["methods"]["t2"]["state"] == ReadinessState.READY.value

    # Prepare T3-G
    p3 = client.post(f"/api/product/projects/{pid}/prepare", json={"method": "t3-g"})
    assert p3.status_code == 200
    assert p3.json()["method"] == "t3-g"
    assert "z3.Solver()" in p3.json()["code"]

    # Approve T3-G
    a3 = client.post(f"/api/product/projects/{pid}/approve-artifact", json={"method": "t3-g"})
    assert a3.status_code == 200
    assert a3.json()["readiness"]["methods"]["t3-g"]["state"] == ReadinessState.READY.value

def test_ambiguity_triggers_clarification():
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("README.md", "# Project\nNote: The cancellation refund logic is currently ambiguous and TBD.\n")
        zf.writestr("src/app.py", "def cancel(): pass\n")
    zip_buf.seek(0)

    res = client.post("/api/product/projects/import-zip", files={"file": ("ambig.zip", zip_buf.getvalue(), "application/zip")})
    assert res.status_code == 200
    pid = res.json()["project_id"]

    # Readiness should show REQUIRES_USER_INPUT
    r = client.get(f"/api/product/projects/{pid}/readiness").json()
    assert r["methods"]["t1"]["state"] == ReadinessState.REQUIRES_USER_INPUT.value

    # Prepare without clarification prompts user input
    prep = client.post(f"/api/product/projects/{pid}/prepare", json={"method": "t1"}).json()
    assert prep.get("requires_clarification") is True

    # Prepare with user clarification choice unblocks
    prep_ok = client.post(f"/api/product/projects/{pid}/prepare", json={
        "method": "t1",
        "options": {"clarification_choice": "Strictly reject invalid transitions"}
    }).json()
    assert prep_ok.get("method") == "t1"
    assert prep_ok.get("lifecycle") == ArtifactLifecycle.STRUCTURALLY_VALIDATED.value
