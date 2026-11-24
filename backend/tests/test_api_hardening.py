"""API boundary hardening: runtime key changes and cross-origin access."""
from fastapi.testclient import TestClient

from provenance.api.app import app
from provenance.config import get_settings

client = TestClient(app)


def _with_env(monkeypatch, **env):
    for k, v in env.items():
        if v is None:
            monkeypatch.delenv(k, raising=False)
        else:
            monkeypatch.setenv(k, v)
    get_settings.cache_clear()


def test_runtime_key_change_is_refused_outside_development(monkeypatch):
    _with_env(monkeypatch, APP_ENV="production", PROVENANCE_ALLOW_RUNTIME_KEY_CONFIG=None, GROQ_API_KEY=None)
    try:
        res = client.post("/api/config/llm-provider", json={"api_key": "attacker-key"})
        assert res.status_code == 403
        assert get_settings().groq_api_key is None
    finally:
        get_settings.cache_clear()


def test_runtime_key_test_endpoint_is_refused_outside_development(monkeypatch):
    _with_env(monkeypatch, APP_ENV="production", PROVENANCE_ALLOW_RUNTIME_KEY_CONFIG=None)
    try:
        assert client.post("/api/config/llm-provider/test").status_code == 403
    finally:
        get_settings.cache_clear()


def test_unknown_origin_is_not_granted_cors():
    res = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert res.headers.get("access-control-allow-origin") is None


def test_oversized_upload_is_rejected_with_413(monkeypatch):
    from provenance.core import zip_import

    monkeypatch.setattr(zip_import, "MAX_ARCHIVE_BYTES", 64 * 1024)
    big = b"\0" * (256 * 1024)
    res = client.post("/api/product/projects/import-zip", files={"file": ("big.zip", big, "application/zip")})
    assert res.status_code == 413
    assert "exceeds" in res.json()["detail"]


import pytest


@pytest.mark.parametrize("bad", ["..", ".", "../order-service", "imported/../..", "a/b", "x" * 200, ""])
def test_malformed_project_ids_resolve_to_nothing(bad):
    from provenance.core.projects import get_project_dir

    assert get_project_dir(bad) is None


def test_t3l_rejects_traversal_project_id():
    from provenance.verification.runners import VerificationStatus, run_t3_l_verification

    assert run_t3_l_verification("../projects/order-service").status == VerificationStatus.ERROR
