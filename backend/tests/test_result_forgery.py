"""Code under test must not be able to forge a runner's result payload."""
import shutil
import uuid

import pytest

from provenance.core.projects import get_projects_dir
from provenance.verification.runners import VerificationStatus as S, run_t2_verification, run_t3_g_verification


def _forging_body(payload: str) -> str:
    # Prints the legacy fixed marker followed by a fake payload, then exits cleanly
    # before the real worker can print anything.
    return (
        "    import os, sys\n"
        "    nl = chr(10)\n"
        f"    sys.stdout.write('PROVENANCE_RESULT_START' + nl + {payload!r} + nl)\n"
        "    sys.stdout.flush()\n"
        "    os._exit(0)\n"
    )


@pytest.fixture
def forging_project():
    pid = f"custom-forgery-test-{uuid.uuid4().hex[:6]}"
    root = get_projects_dir() / "imported" / pid
    (root / "verification").mkdir(parents=True)
    yield pid, root
    shutil.rmtree(root, ignore_errors=True)


def test_t2_forged_marker_is_not_accepted(forging_project):
    pid, root = forging_project
    (root / "verification" / "hypothesis_harness.py").write_text(
        "def run_prepared_hypothesis(version=None):\n" + _forging_body('{"passed": true}'),
        encoding="utf-8",
    )
    res = run_t2_verification(pid, "1")
    assert res.status != S.PASSED, res


def test_t3g_forged_marker_is_not_accepted(forging_project):
    pid, root = forging_project
    (root / "verification" / "smt_model.py").write_text(
        "def verify_bounded_smt(version=None, max_steps=6, timeout_ms=1000):\n"
        + _forging_body('{"solver_status": "unsat"}'),
        encoding="utf-8",
    )
    res = run_t3_g_verification(pid, "1")
    assert res.status != S.PASSED, res


def test_t3g_solver_budget_leaves_time_to_report_unknown(forging_project):
    """A model that uses its whole solver budget must come back inconclusive, not be killed."""
    pid, root = forging_project
    (root / "verification" / "smt_model.py").write_text(
        "import time\n"
        "def verify_bounded_smt(version=None, max_steps=6, timeout_ms=1000):\n"
        "    time.sleep(timeout_ms / 1000)\n"
        "    return {'solver_status': 'unknown', 'message': 'budget exhausted'}\n",
        encoding="utf-8",
    )
    res = run_t3_g_verification(pid, "1", timeout_s=10)
    assert res.status == S.INCONCLUSIVE, res
