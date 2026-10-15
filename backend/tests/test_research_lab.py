from __future__ import annotations
import tempfile
from pathlib import Path
import pytest
from starlette.testclient import TestClient

from provenance.config import ROOT_DIR
from provenance.api.app import app
from provenance.storage.db import init_db, get_experiment, list_experiments
from provenance.research import (
    get_corpus_summary,
    list_benchmark_tasks,
    get_benchmark_task,
    get_task_mutants,
    evaluate_against_oracle,
    OracleEvaluationError,
    run_benchmark_experiment,
    wilson_score_interval,
)

client = TestClient(app)

# ==============================================================================
# 1. Benchmark Corpus Integrity Tests
# ==============================================================================

def test_benchmark_corpus_structure():
    summary = get_corpus_summary()
    assert summary["task_count"] == 20
    assert summary["total_mutants"] == 80
    assert summary["clean_controls_count"] == 20
    assert summary["by_domain"]["access_control"] == 10
    assert summary["by_domain"]["state_machine"] == 10
    assert summary["total_domain_space"] > 0

def test_list_and_get_tasks():
    tasks = list_benchmark_tasks()
    assert len(tasks) == 20
    task_ids = [t["task_id"] for t in tasks]
    assert "SM-01" in task_ids
    assert "AC-01" in task_ids

    task = get_benchmark_task("SM-01")
    assert task is not None
    assert task["task_id"] == "SM-01"
    assert "correct_implementation" in task
    assert "properties" in task
    assert task["mutant_count"] == 4

def test_get_nonexistent_task():
    assert get_benchmark_task("NON-EXISTENT-TASK") is None

def test_get_task_mutants():
    mutants = get_task_mutants("AC-01")
    assert len(mutants) == 4
    for m in mutants:
        assert "mutant_id" in m
        assert "source" in m
        assert "oracle" in m
        assert m["oracle"]["label"] == "FAULTY"

# ==============================================================================
# 2. Independent Oracle Verification Tests
# ==============================================================================

def test_clean_control_evaluation():
    # Clean control for SM-01 must pass with 0 mismatches
    res = evaluate_against_oracle("SM-01", is_clean_control=True)
    assert res["label"] == "CORRECT"
    assert res["mismatch_count"] == 0
    assert res["counterexample"] is None
    assert "independence_statement" in res

def test_clean_control_evaluation_ac():
    # Clean control for AC-01 must pass with 0 mismatches
    res = evaluate_against_oracle("AC-01", is_clean_control=True)
    assert res["label"] == "CORRECT"
    assert res["mismatch_count"] == 0

def test_mutant_evaluation_detects_fault():
    mutants = get_task_mutants("SM-01")
    m0 = mutants[0]
    res = evaluate_against_oracle("SM-01", candidate_source=m0["source"])
    assert res["label"] == "FAULTY"
    assert res["mismatch_count"] > 0
    assert res["counterexample"] is not None
    assert "actual" in res["counterexample"]
    assert "expected" in res["counterexample"]

def test_oracle_missing_arguments_error():
    with pytest.raises(OracleEvaluationError):
        evaluate_against_oracle("SM-01")

def test_oracle_invalid_source_error():
    with pytest.raises(OracleEvaluationError):
        evaluate_against_oracle("SM-01", candidate_source="invalid syntax ::: def")

# ==============================================================================
# 3. Statistical Calculations & Metric Rigor Tests
# ==============================================================================

def test_wilson_score_interval_bounds():
    # Perfect score: 80 out of 80
    lower, upper = wilson_score_interval(80, 80, 0.95)
    assert lower > 0.95
    assert upper == 1.0

    # 50 out of 100
    lower_mid, upper_mid = wilson_score_interval(50, 100, 0.95)
    assert 0.39 < lower_mid < 0.42
    assert 0.58 < upper_mid < 0.61

    # Empty denominator
    assert wilson_score_interval(0, 0) == (0.0, 0.0)

# ==============================================================================
# 4. Reproducible Benchmark Experiment Execution & Persistence
# ==============================================================================

def test_benchmark_experiment_lifecycle():
    with tempfile.TemporaryDirectory() as td:
        db_p = Path(td) / "research_test.db"
        init_db(db_p)

        # Run on 2 tasks (8 mutants, 2 clean controls)
        exp = run_benchmark_experiment(
            name="CI Regression Evaluation",
            task_ids=["SM-01", "AC-01"],
            db_path=db_p,
        )
        assert exp["experiment_id"].startswith("exp-")
        metrics = exp["metrics"]
        assert metrics["total_tasks_evaluated"] == 2
        assert metrics["total_mutants_evaluated"] == 8
        assert metrics["mutants_detected"] == 8
        assert metrics["detection_score_formatted"] == "8/8"
        assert metrics["clean_controls_tested"] == 2
        assert metrics["clean_controls_passed"] == 2
        assert metrics["false_alarms"] == 0
        assert metrics["false_alarm_score_formatted"] == "0/2"

        # Persistence check
        saved = get_experiment(exp["experiment_id"], path=db_p)
        assert saved is not None
        assert saved["experiment_id"] == exp["experiment_id"]
        assert saved["status"] == "completed"
        assert saved["metrics"]["mutants_detected"] == 8

        listed = list_experiments(path=db_p)
        assert len(listed) >= 1
        assert any(e["experiment_id"] == exp["experiment_id"] for e in listed)

# ==============================================================================
# 5. Research Lab API Endpoints Tests
# ==============================================================================

def test_api_research_stats():
    res = client.get("/api/research/stats")
    assert res.status_code == 200
    data = res.json()
    assert data["task_count"] == 20
    assert data["total_mutants"] == 80

def test_api_research_tasks():
    res = client.get("/api/research/tasks")
    assert res.status_code == 200
    tasks = res.json()
    assert len(tasks) == 20

def test_api_research_task_detail():
    res = client.get("/api/research/tasks/SM-01")
    assert res.status_code == 200
    data = res.json()
    assert data["task_id"] == "SM-01"
    assert "correct_implementation" in data

def test_api_research_task_not_found():
    res = client.get("/api/research/tasks/UNKNOWN-99")
    assert res.status_code == 404

def test_api_research_evaluate_clean():
    res = client.post("/api/research/evaluate", json={"task_id": "SM-01", "is_clean_control": True})
    assert res.status_code == 200
    data = res.json()
    assert data["label"] == "CORRECT"
    assert data["mismatch_count"] == 0

def test_api_research_evaluate_mutant():
    mutants = get_task_mutants("SM-01")
    res = client.post("/api/research/evaluate", json={"task_id": "SM-01", "candidate_source": mutants[0]["source"]})
    assert res.status_code == 200
    data = res.json()
    assert data["label"] == "FAULTY"
    assert data["mismatch_count"] > 0

def test_api_research_run_experiment():
    res = client.post("/api/research/experiments/run", json={"name": "API Experiment", "task_ids": ["SM-01"]})
    assert res.status_code == 200
    data = res.json()
    assert "experiment_id" in data
    assert data["metrics"]["total_tasks_evaluated"] == 1
    assert data["metrics"]["total_mutants_evaluated"] == 4

    exp_id = data["experiment_id"]
    get_res = client.get(f"/api/research/experiments/{exp_id}")
    assert get_res.status_code == 200
    assert get_res.json()["experiment_id"] == exp_id

# ==============================================================================
# 6. Metric Semantics & Attribution Guard Tests
# ==============================================================================

def test_experiment_metric_semantics_and_denominators():
    exp = run_benchmark_experiment(name="Semantics Check", task_ids=["SM-01"])
    m = exp["metrics"]
    c = exp["config"]

    # Must be explicitly labeled as oracle evaluation, NOT active-method accuracy
    assert m["is_active_method_metric"] is False
    assert m["active_methods_evaluated"] == []
    assert "Independent Executable Oracle" in m["evaluation_procedure"]
    assert "Does NOT measure active Workstation verification method" in m["metric_semantic_scope"]
    assert c["evaluation_type"] == "oracle_conformance_evaluation"

    # Explicit denominators
    assert m["mutant_denominator"] == 4
    assert m["total_mutants_evaluated"] == 4
    assert m["mutants_detected"] == 4
    assert m["oracle_mutant_detection_ratio"] == "4/4"
    assert m["clean_control_denominator"] == 1
    assert m["clean_controls_tested"] == 1
    assert m["clean_controls_passed"] == 1
    assert m["oracle_clean_control_score_formatted"] == "1/1"
    assert m["false_alarms"] == 0
    assert m["oracle_false_alarm_ratio"] == "0/1"

    # Explicit accounting of edge outcomes
    assert "timeouts" in m and m["timeouts"] == 0
    assert "errors" in m and m["errors"] == 0
    assert "unsupported_tasks" in m and m["unsupported_tasks"] == 0
    assert "inconclusive_results" in m and m["inconclusive_results"] == 0

    # Wilson confidence bounds and non-generalization notice
    assert "statistical_scope" in m
    assert "does not represent generalizable accuracy across arbitrary external software" in m["statistical_scope"]
