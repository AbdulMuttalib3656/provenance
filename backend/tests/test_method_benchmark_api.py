"""The Research Lab shows the recorded benchmark, never made-up numbers."""
import json

from fastapi.testclient import TestClient

from provenance.api.app import app
from provenance.research import method_benchmark

client = TestClient(app)


def test_endpoint_serves_recorded_results():
    data = client.get("/api/research/method-benchmark").json()
    assert data["available"] is True
    recorded = json.loads(method_benchmark.RESULTS_PATH.read_text(encoding="utf-8"))
    assert data["case_count"] == len(recorded["cases"])
    prov = data["metrics"]["provenance"]
    assert prov["detected"] == sum(
        1 for c in recorded["cases"] if c["buggy"] and (c["examples"]["detected"] or c["properties"]["detected"])
    )
    assert {c["variant"] for c in data["cases"]} >= {"correct"}
    assert all("evidence" in c for c in data["cases"])


def test_endpoint_reports_missing_results(monkeypatch, tmp_path):
    monkeypatch.setattr(method_benchmark, "RESULTS_PATH", tmp_path / "missing.json")
    data = client.get("/api/research/method-benchmark").json()
    assert data == {"available": False, "message": method_benchmark.MISSING_MESSAGE}
