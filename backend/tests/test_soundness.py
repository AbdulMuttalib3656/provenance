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
