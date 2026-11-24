"""Repaired candidate versions must be verified as themselves, not as V1."""
import json
import shutil

import pytest

from provenance.core.projects import add_project_version, get_project, get_project_dir
from provenance.verification.runners import (
    VerificationStatus as S,
    run_t1_verification,
    run_t2_verification,
    run_t3_g_verification,
)

PID = "order-service"
VER = "7"


@pytest.fixture
def repaired_v7():
    p_dir = get_project_dir(PID)
    meta = p_dir / ".provenance_meta.json"
    meta_before = meta.read_text(encoding="utf-8") if meta.exists() else None
    target = p_dir / "src" / f"order_service_v{VER}.py"
    # V2 is the corrected implementation, so a faithful V7 run must pass where V1 fails.
    shutil.copyfile(p_dir / "src" / "order_service_v2.py", target)
    add_project_version(PID, VER)
    yield
    target.unlink(missing_ok=True)
    if meta_before is None:
        meta.unlink(missing_ok=True)
    else:
        meta.write_text(meta_before, encoding="utf-8")


def test_repaired_demo_version_is_listed(repaired_v7):
    assert VER in get_project(PID)["versions"]


def test_t1_runs_the_requested_version(repaired_v7):
    assert run_t1_verification(PID, "1").status == S.FAILED
    assert run_t1_verification(PID, VER).status == S.PASSED


def test_t2_runs_the_requested_version(repaired_v7):
    assert run_t2_verification(PID, VER).status == S.PASSED


def test_t3g_does_not_model_unknown_versions_as_v1(repaired_v7):
    assert run_t3_g_verification(PID, VER).status == S.UNSUPPORTED


def test_listed_versions_only_include_existing_files():
    p_dir = get_project_dir(PID)
    meta = p_dir / ".provenance_meta.json"
    before = meta.read_text(encoding="utf-8") if meta.exists() else None
    try:
        meta.write_text(json.dumps({"versions": ["1", "99"]}), encoding="utf-8")
        assert "99" not in get_project(PID)["versions"]
    finally:
        if before is None:
            meta.unlink(missing_ok=True)
        else:
            meta.write_text(before, encoding="utf-8")
