"""Metrics for the method benchmark in benchmarks/ (shared by the API and benchmarks/report.py).

The numbers come only from benchmarks/results/results.json, which `python -m benchmarks.run` writes.
"""
from __future__ import annotations

import json
import statistics
from typing import Any

from ..config import ROOT_DIR
from .evaluator import wilson_score_interval

RESULTS_PATH = ROOT_DIR / "benchmarks" / "results" / "results.json"
MISSING_MESSAGE = "No recorded benchmark run. Generate one with: python -m benchmarks.run"

METHODS = [
    ("examples", "Unit tests only (spec examples)"),
    ("llm_tests", "LLM-written unit tests (from the spec)"),
    ("properties", "Hypothesis properties only (T2)"),
    ("provenance", "PROVENANCE T1 + T2 (examples or properties)"),
    ("llm", "LLM-only judge"),
]


def flag(row: dict, method: str) -> bool | None:
    """Whether a method flagged this case as defective (None when the method did not run)."""
    if method == "provenance":
        return row["examples"]["detected"] or row["properties"]["detected"]
    if method in ("llm", "llm_tests"):
        v = row.get(method)
        return None if v is None else bool(v["detected"])
    return row[method]["detected"]


def evidence(row: dict) -> str:
    if row["examples"]["detected"]:
        return row["examples"]["reason"]
    if row["properties"]["detected"]:
        return row["properties"]["reason"]
    return ""


def compute_metrics(results: dict) -> dict[str, dict]:
    rows = results["cases"]
    metrics: dict[str, dict] = {}
    for method, label in METHODS:
        judged = [(r, flag(r, method)) for r in rows]
        judged = [(r, f) for r, f in judged if f is not None]
        if not judged:
            metrics[method] = {"available": False, "label": label}
            continue
        buggy = [f for r, f in judged if r["buggy"]]
        clean = [f for r, f in judged if not r["buggy"]]
        tp, fp = sum(buggy), sum(clean)
        m: dict[str, Any] = {
            "available": True,
            "label": label,
            "buggy_total": len(buggy),
            "clean_total": len(clean),
            "detected": tp,
            "false_alarms": fp,
            "detection_rate": tp / len(buggy) if buggy else None,
            "detection_ci": wilson_score_interval(tp, len(buggy)) if buggy else None,
            "false_positive_rate": fp / len(clean) if clean else None,
            "false_positive_ci": wilson_score_interval(fp, len(clean)) if clean else None,
        }
        if method in ("examples", "properties"):
            m["median_wall_s"] = statistics.median(r[method]["wall_seconds"] for r, _ in judged)
            m["median_check_s"] = statistics.median(r[method]["check_seconds"] or 0 for r, _ in judged)
        elif method == "llm_tests":
            walls = [r[method]["wall_seconds"] for r, _ in judged if r[method].get("wall_seconds")]
            m["median_wall_s"] = statistics.median(walls) if walls else None
            m["median_check_s"] = None
            broken = {r["task"] for r, _ in judged if r[method].get("suite_error")}
            m["broken_suites"] = len(broken)
            m["broken_suite_tasks"] = sorted(broken)
            # A suite that fails the correct version flags everything, so also report how the
            # suites did on the tasks where they accepted the correct code.
            wrong = {r["task"] for r, f in judged if not r["buggy"] and f}
            valid = [(r, f) for r, f in judged if r["buggy"] and r["task"] not in wrong and r["task"] not in broken]
            m["suites_rejecting_correct_code"] = len(wrong)
            m["valid_suite_tasks"] = len({r["task"] for r, _ in judged}) - len(wrong | broken)
            m["valid_suite_bugs"] = len(valid)
            m["valid_suite_detected"] = sum(f for _, f in valid)
        elif method == "provenance":
            m["median_wall_s"] = statistics.median(
                r["examples"]["wall_seconds"] + r["properties"]["wall_seconds"] for r, _ in judged
            )
            m["median_check_s"] = statistics.median(
                (r["examples"]["check_seconds"] or 0) + (r["properties"]["check_seconds"] or 0) for r, _ in judged
            )
        else:
            live = [r["llm"]["latency_s"] for r, _ in judged if r["llm"].get("latency_s")]
            m["median_wall_s"] = statistics.median(live) if live else None
            m["median_check_s"] = None
            m["unparsed"] = sum(1 for r, _ in judged if r["llm"]["verdict"] is None)
        metrics[method] = m
    return metrics


def load_summary() -> dict:
    """Payload for GET /api/research/method-benchmark."""
    if not RESULTS_PATH.is_file():
        return {"available": False, "message": MISSING_MESSAGE}
    results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    rows = results["cases"]
    return {
        "available": True,
        "generated_at": results["generated_at"],
        "llm_model": results.get("llm_model"),
        "hypothesis_examples_per_property": results.get("hypothesis_examples_per_property"),
        "task_count": len({r["task"] for r in rows}),
        "case_count": len(rows),
        "buggy_count": sum(r["buggy"] for r in rows),
        "metrics": compute_metrics(results),
        "cases": [
            {
                "task": r["task"],
                "variant": r["variant"],
                "buggy": r["buggy"],
                "flags": {m: flag(r, m) for m, _ in METHODS},
                "evidence": evidence(r),
                "llm_reason": (r.get("llm") or {}).get("reason", ""),
            }
            for r in rows
        ],
    }
