"""User-submitted oracle candidates must never run inside the API process."""
import builtins

from fastapi.testclient import TestClient

from provenance.api.app import app
from provenance.research import corpus

client = TestClient(app)


def _task_id() -> str:
    return corpus.list_benchmark_tasks()[0]["task_id"]


def test_candidate_source_does_not_execute_in_server_process():
    src = "import builtins\nbuiltins.PROVENANCE_ORACLE_ESCAPE = True\ndef f(**kw):\n    return None\n"
    res = client.post("/api/research/evaluate", json={"task_id": _task_id(), "candidate_source": src})
    assert res.status_code == 200, res.text
    assert not hasattr(builtins, "PROVENANCE_ORACLE_ESCAPE")


def test_hanging_candidate_is_stopped(monkeypatch):
    from provenance.research import oracle

    monkeypatch.setattr(oracle, "ORACLE_TIMEOUT_S", 3)
    src = "while True:\n    pass\n"
    res = client.post("/api/research/evaluate", json={"task_id": _task_id(), "candidate_source": src})
    assert res.status_code == 400
    assert "timed out" in res.json()["detail"].lower()
