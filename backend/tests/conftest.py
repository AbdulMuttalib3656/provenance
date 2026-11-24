import os
import sys

# Tests must not depend on a developer's local .env (for example a real GROQ_API_KEY).
# Uploaded test projects go to a throwaway folder instead of projects/imported.
import tempfile
from pathlib import Path

os.environ["PROVENANCE_IMPORTED_DIR"] = tempfile.mkdtemp(prefix="provenance-test-imports-")
os.environ["PROVENANCE_SKIP_DOTENV"] = "1"
os.environ.pop("GROQ_API_KEY", None)

# Ensure backend/src is on the import path
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


import pytest

_DEMO_DIRS = ["order-service", "access-control", "clean-reference"]


@pytest.fixture(autouse=True, scope="session")
def _restore_demo_projects():
    """Tests apply repairs and prepare artifacts on demo projects; undo that afterwards
    so repaired stubs never leak into the repository or later runs."""
    root = Path(__file__).resolve().parents[2] / "projects"

    def snapshot():
        files = {}
        for d in _DEMO_DIRS:
            for f in (root / d).rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts and ".hypothesis" not in f.parts:
                    files[f] = f.read_bytes()
        return files

    before = snapshot()
    yield
    for f in set(snapshot()) - set(before):
        f.unlink(missing_ok=True)
    for f, data in before.items():
        if not f.exists() or f.read_bytes() != data:
            f.write_bytes(data)
