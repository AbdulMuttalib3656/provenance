"""Request IDs, structured logs and the request size limit."""
import json
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from provenance.api.app import app
from provenance.api.middleware import RequestContextMiddleware
from provenance.logging_setup import JsonFormatter

client = TestClient(app)


def test_every_response_carries_a_request_id():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert len(res.headers["x-request-id"]) >= 8


def test_incoming_request_id_is_echoed():
    res = client.get("/api/health", headers={"X-Request-ID": "abc123"})
    assert res.headers["x-request-id"] == "abc123"


def _small_app(limit: int) -> TestClient:
    mini = FastAPI()

    @mini.post("/api/echo")
    async def echo(payload: dict):
        return payload

    mini.add_middleware(RequestContextMiddleware, max_body_bytes=limit)
    return TestClient(mini)


def test_body_over_limit_is_rejected_with_413():
    c = _small_app(limit=100)
    res = c.post("/api/echo", content=json.dumps({"x": "y" * 500}), headers={"content-type": "application/json"})
    assert res.status_code == 413


def test_chunked_body_over_limit_is_rejected():
    c = _small_app(limit=100)

    def gen():
        for _ in range(10):
            yield b"a" * 50

    res = c.post("/api/echo", content=gen(), headers={"content-type": "application/json"})
    assert res.status_code == 413


def test_body_under_limit_passes():
    c = _small_app(limit=1000)
    assert c.post("/api/echo", json={"x": 1}).json() == {"x": 1}


def test_json_formatter_includes_extra_fields():
    rec = logging.LogRecord("provenance.http", logging.INFO, __file__, 1, "GET /api/x 200", (), None)
    rec.request_id = "r1"
    rec.status = 200
    out = json.loads(JsonFormatter().format(rec))
    assert out["msg"] == "GET /api/x 200"
    assert out["request_id"] == "r1" and out["status"] == 200 and out["level"] == "INFO"


def test_health_reports_dependency_checks():
    body = client.get("/api/health").json()
    assert body["status"] == "healthy"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["z3"].startswith("ok")
    assert body["checks"]["hypothesis"].startswith("ok")
    assert "version" in body
