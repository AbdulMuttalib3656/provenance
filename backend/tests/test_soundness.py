"""Regression tests: the pipeline must never report a pass that no method earned."""
from unittest import mock

import pytest

from provenance.verification import orchestrator
from provenance.verification.runners import MethodResult, VerificationStatus as S


def _run_with(statuses: dict[str, S]):
    patches = {
        "t1": "run_t1_verification",
        "t2": "run_t2_verification",
        "t3-g": "run_t3_g_verification",
        "t3-l": "run_t3_l_verification",
        "t3-i": "run_t3_i_verification",
    }
    ctx = [mock.patch.object(orchestrator, "record_run")]
    for m, st in statuses.items():
        ctx.append(mock.patch.object(orchestrator, patches[m], return_value=MethodResult(method=m, status=st)))
    for c in ctx:
        c.start()
    try:
        return orchestrator.execute_verification_pipeline("order-service", "1", list(statuses))
    finally:
        for c in ctx:
            c.stop()


@pytest.mark.parametrize("other", [S.INCONCLUSIVE])
def test_inconclusive_method_prevents_overall_pass(other):
    result = _run_with({"t1": S.PASSED, "t3-g": other})
    assert result["status"] != "passed"


def test_all_passed_is_reported_as_passed():
    assert _run_with({"t1": S.PASSED, "t2": S.PASSED})["status"] == "passed"


def test_t3l_never_passes_without_doing_work(monkeypatch):
    from provenance.config import get_settings
    from provenance.verification.runners import run_t3_l_verification

    monkeypatch.setenv("GROQ_API_KEY", "dummy-key-for-test")
    get_settings.cache_clear()
    try:
        res = run_t3_l_verification("order-service")
    finally:
        get_settings.cache_clear()
    assert res.status != S.PASSED
    assert res.details.get("verification_performed") is False


def _import_generic_project(client):
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("src/service.py", "def compute(x):\n    return x * 2\n")
    res = client.post("/api/product/projects/import-zip", files={"file": ("svc.zip", buf.getvalue(), "application/zip")})
    assert res.status_code == 200
    return res.json()["project_id"]


def test_generated_scaffolds_cannot_produce_pass_or_fake_findings():
    from fastapi.testclient import TestClient

    from provenance.api.app import app
    from provenance.core.preparation import approve_artifact, prepare_artifact

    client = TestClient(app)
    pid = _import_generic_project(client)
    for m in ("t1", "t2", "t3-g"):
        prepare_artifact(pid, m)
        approve_artifact(pid, m)

    data = client.post("/api/verify", json={"project_id": pid, "version": "1", "methods": ["t1", "t2", "t3-g"]}).json()
    statuses = {m: r["status"] for m, r in data["results"].items()}
    assert statuses == {"t1": "unsupported", "t2": "unsupported", "t3-g": "unsupported"}, statuses
    assert data["status"] != "passed"
    assert data["fault_count"] == 0


def test_order_service_smt_scaffold_is_not_a_proof(monkeypatch):
    from provenance.core import preparation

    # Do not persist preparation state for the shared demo project.
    monkeypatch.setattr(preparation, "save_preparation_meta", lambda *a, **k: None)
    code = preparation.prepare_artifact("order-service", "t3-g", candidate_version="2")["code"]
    scope: dict = {}
    exec(compile(code, "smt_scaffold", "exec"), scope)
    assert scope["verify_bounded_smt"](version="2").get("unsupported") is True


@pytest.mark.parametrize("body", [
    "assert 1",
    "assert 'x'",
    "import os\n    assert os is not None",
    "import os\n    assert hasattr(os, '__name__')",
    "import os\n    assert hasattr(os, '__file__')",
])
def test_placeholder_detector_rejects_tautologies(body):
    from provenance.core.preparation import PreparationError, validate_no_placeholder_assertions

    with pytest.raises(PreparationError):
        validate_no_placeholder_assertions(f"def test_x():\n    {body}\n")


def test_placeholder_detector_accepts_real_assertion():
    from provenance.core.preparation import validate_no_placeholder_assertions

    validate_no_placeholder_assertions("def test_x():\n    assert sorted([2, 1]) == [1, 2]\n")


def test_t3l_is_not_reported_ready_when_a_key_exists(monkeypatch):
    from provenance.config import get_settings
    from provenance.core.readiness import ReadinessState, assess_readiness

    monkeypatch.setenv("GROQ_API_KEY", "dummy")
    get_settings.cache_clear()
    try:
        state = assess_readiness("order-service")["methods"]["t3-l"]["state"]
    finally:
        get_settings.cache_clear()
    assert state == ReadinessState.UNSUPPORTED.value


def test_unapproved_draft_does_not_disable_existing_harness(monkeypatch):
    """A prepared-but-unapproved draft is never written to disk, so it cannot make
    the project's own tests or harness stale."""
    from provenance.core import readiness

    draft = {"lifecycle": "structurally_validated", "candidate_fingerprint": "0000stale000"}
    monkeypatch.setattr(readiness, "load_preparation_meta", lambda pid: {"t1": dict(draft), "t2": dict(draft)})
    methods = readiness.assess_readiness("order-service")["methods"]
    assert methods["t1"]["state"] == readiness.ReadinessState.READY.value
    assert methods["t2"]["state"] == readiness.ReadinessState.READY.value


def test_approved_artifact_for_old_candidate_is_stale(monkeypatch):
    from provenance.core import readiness

    approved = {"lifecycle": "reviewed_approved", "candidate_fingerprint": "0000stale000"}
    monkeypatch.setattr(readiness, "load_preparation_meta", lambda pid: {"t2": dict(approved)})
    state = readiness.assess_readiness("order-service")["methods"]["t2"]["state"]
    assert state == readiness.ReadinessState.REQUIRES_PREPARATION.value
