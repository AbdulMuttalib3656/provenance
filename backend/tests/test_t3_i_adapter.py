"""Unit and integration tests for the T3-I CEGIS-Flow loop-invariant adapter."""
from __future__ import annotations

import builtins
import sys
import types
from unittest import mock

import pytest

from provenance.verification import ACTIVE_METHODS, is_active_method, orchestrator
from provenance.verification.runners import (
    VerificationStatus as S,
    run_t3_i_source,
    run_t3_i_verification,
)


def _fake_cegis_module(payload):
    mod = types.ModuleType("cegis_flow")
    adapter = types.ModuleType("cegis_flow.adapter")

    def prove_python_loop(source, time_s=30.0, method="gflownet"):
        if callable(payload):
            return payload(source, time_s, method)
        return payload

    adapter.prove_python_loop = prove_python_loop
    mod.adapter = adapter
    return mod, adapter


def test_t3_i_is_registered_active_method():
    assert "t3-i" in ACTIVE_METHODS
    assert is_active_method("t3-i")


def test_t3_i_path_traversal_rejected():
    res = run_t3_i_verification("../projects/order-service")
    assert res.status == S.ERROR


@pytest.mark.parametrize(
    ("adapter_status", "expected", "faults"),
    [
        ("PASSED", S.PASSED, 0),
        ("FAILED", S.FAILED, 1),
        ("INCONCLUSIVE", S.INCONCLUSIVE, 0),
        ("UNSUPPORTED", S.UNSUPPORTED, 0),
    ],
)
def test_t3_i_status_mapping(monkeypatch, adapter_status, expected, faults):
    mod, adapter = _fake_cegis_module({
        "status": adapter_status,
        "verdict": {"PASSED": "VERIFIED", "FAILED": "FALSIFIED", "INCONCLUSIVE": "UNKNOWN"}.get(adapter_status),
        "invariant": "y == 2*x" if adapter_status == "PASSED" else None,
        "trace": [{"x": 1}] if adapter_status == "FAILED" else None,
        "vars": ["x", "y"],
        "reason": "test reason",
        "calls": 5,
    })
    monkeypatch.setitem(sys.modules, "cegis_flow", mod)
    monkeypatch.setitem(sys.modules, "cegis_flow.adapter", adapter)

    res = run_t3_i_source("def f(n):\n    return n\n", timeout_s=5.0)
    assert res.method == "t3-i"
    assert res.status == expected
    assert res.fault_count == faults
    assert res.details["executed_candidate"] is False


def test_t3_i_unknown_status_fails_closed(monkeypatch):
    mod, adapter = _fake_cegis_module({"status": "MYSTERY"})
    monkeypatch.setitem(sys.modules, "cegis_flow", mod)
    monkeypatch.setitem(sys.modules, "cegis_flow.adapter", adapter)

    res = run_t3_i_source("def f():\n    pass\n")
    assert res.status == S.ERROR


def test_t3_i_missing_package_returns_unsupported(monkeypatch):
    monkeypatch.delitem(sys.modules, "cegis_flow", raising=False)
    monkeypatch.delitem(sys.modules, "cegis_flow.adapter", raising=False)
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name.startswith("cegis_flow"):
            raise ImportError("No module named 'cegis_flow'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    res = run_t3_i_source("def f():\n    pass\n")
    assert res.status == S.UNSUPPORTED
    assert res.details.get("installed") is False


def test_t3_i_orchestrator_never_masks_inconclusive(monkeypatch):
    mod, adapter = _fake_cegis_module({"status": "INCONCLUSIVE", "reason": "budget"})
    monkeypatch.setitem(sys.modules, "cegis_flow", mod)
    monkeypatch.setitem(sys.modules, "cegis_flow.adapter", adapter)

    with mock.patch.object(orchestrator, "record_run"):
        out = orchestrator.execute_verification_pipeline("order-service", "1", ["t3-i"])
    assert out["results"]["t3-i"]["status"] == "inconclusive"
    assert out["status"] == "inconclusive"


def test_t3_i_live_cegis_flow_adapter_when_installed():
    pytest.importorskip("cegis_flow")

    provable = (
        "def double_loop(n):\n"
        "    assume(n >= 0)\n"
        "    x = 0\n"
        "    y = 0\n"
        "    while x < n:\n"
        "        x = x + 1\n"
        "        y = y + 2\n"
        "    assert y == 2 * n\n"
    )
    buggy = (
        "def buggy_loop(n):\n"
        "    assume(n >= 1)\n"
        "    x = 0\n"
        "    y = 0\n"
        "    while x < n:\n"
        "        x = x + 1\n"
        "        y = y + 2\n"
        "    assert y == 3 * n\n"
    )

    ok_res = run_t3_i_source(provable, timeout_s=20.0, method="ice_enumerate")
    assert ok_res.status == S.PASSED
    assert ok_res.details["invariant"]

    bad_res = run_t3_i_source(buggy, timeout_s=20.0, method="ice_enumerate")
    assert bad_res.status == S.FAILED
    assert bad_res.fault_count == 1
    assert bad_res.findings[0].counterexample
