"""Uploaded projects live in a configurable folder, so tests and deployments keep them apart."""
import io
import zipfile

from fastapi.testclient import TestClient

from provenance.api.app import app
from provenance.config import ROOT_DIR


def test_uploads_go_to_the_configured_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("PROVENANCE_IMPORTED_DIR", str(tmp_path))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("src/app.py", "def f():\n    return 1\n")
    client = TestClient(app)
    pid = client.post("/api/product/projects/import-zip", files={"file": ("a.zip", buf.getvalue(), "application/zip")}).json()["project_id"]

    assert (tmp_path / pid / "src" / "app.py").is_file()
    assert not (ROOT_DIR / "projects" / "imported" / pid).exists()
    assert pid in {p["project_id"] for p in client.get("/api/product/projects").json()}
