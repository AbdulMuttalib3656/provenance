"""Optional HTTP Basic auth for public deployments."""
import base64

from fastapi import FastAPI
from fastapi.testclient import TestClient

from provenance.api.middleware import BasicAuthMiddleware


def _client(credentials: str | None) -> TestClient:
    app = FastAPI()

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/projects")
    def projects():
        return []

    app.add_middleware(BasicAuthMiddleware, credentials=credentials)
    return TestClient(app)


def _hdr(user: str, pw: str) -> dict:
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def test_disabled_when_not_configured():
    assert _client(None).get("/api/projects").status_code == 200


def test_requires_credentials_when_configured():
    c = _client("demo:s3cret")
    res = c.get("/api/projects")
    assert res.status_code == 401
    assert res.headers["www-authenticate"].startswith("Basic")
    assert c.get("/api/projects", headers=_hdr("demo", "wrong")).status_code == 401
    assert c.get("/api/projects", headers=_hdr("demo", "s3cret")).status_code == 200


def test_health_stays_open_for_platform_probes():
    assert _client("demo:s3cret").get("/api/health").status_code == 200
