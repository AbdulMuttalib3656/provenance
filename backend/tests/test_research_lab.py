from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from provenance.api.app import app
from provenance.config import ROOT_DIR
from provenance.research import (
    OracleEvaluationError,
    evaluate_against_oracle,
    get_benchmark_task,
    get_corpus_summary,
    get_task_mutants,
    list_benchmark_tasks,
    run_benchmark_experiment,
    wilson_score_interval,
)
from provenance.storage.db import get_experiment, init_db, list_experiments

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


# ==============================================================================
# 7. Absence of Overconfident Claims & UI Semantics
# ==============================================================================

def test_research_frontend_absence_of_overconfident_claims():
    research_js = ROOT_DIR / 'frontend' / 'js' / 'views' / 'research.js'
    assert research_js.is_file(), 'research.js must exist'
    content = research_js.read_text(encoding='utf-8')

    # Overconfident and hardcoded benchmark presentations must be eliminated
    assert 'SYSTEM-LEVEL VERIFICATION EVALUATION' not in content
    assert 'VALIDATED BENCHMARK' not in content
    assert '80 / 80 (100.0%)' not in content
    assert '20 / 20 (100.0%)' not in content
    assert '100% accuracy' not in content.lower()
    assert 'zero false positives' not in content.lower()
    assert 'proven correct' not in content.lower()

    # Evidence-first heading and description must be present
    assert 'Research & Experimental Evidence' in content
    assert 'do not establish universal software correctness' in content
    assert 'No Benchmark Experiment Runs Recorded Yet' in content

def test_experiment_edge_outcome_accounting():
    exp = run_benchmark_experiment(name='Edge Accounting Test', task_ids=['SM-01'])
    m = exp['metrics']
    assert 'timeouts' in m
    assert 'errors' in m
    assert 'unsupported_tasks' in m
    assert 'inconclusive_results' in m
    assert m['timeouts'] >= 0
    assert m['errors'] >= 0
    assert m['unsupported_tasks'] >= 0
    assert m['inconclusive_results'] >= 0

def test_research_vs_workstation_isolation():
    from provenance.core.projects import list_projects
    from provenance.storage.db import list_runs

    initial_projects = list_projects()
    initial_runs = list_runs()

    # Running a research benchmark experiment must NOT affect active workstation projects or runs
    exp = run_benchmark_experiment(name='Isolation Check', task_ids=['SM-01'])
    assert exp['experiment_id'].startswith('exp-')

    after_projects = list_projects()
    after_runs = list_runs()

    assert len(initial_projects) == len(after_projects)
    assert len(initial_runs) == len(after_runs)


# ==============================================================================
# 8. Final Research Lab Correction Verification Tests (Section 12 Requirements)
# ==============================================================================

def test_overview_does_not_contain_oversized_score_or_auto_execution():
    research_js = ROOT_DIR / "frontend" / "js" / "views" / "research.js"
    content = research_js.read_text(encoding="utf-8")

    # Overview must NOT have promotional score cards or execute buttons
    overview_fn_start = content.rfind("renderOverviewTab(container)")
    overview_fn_end = content.rfind("renderMethodComparisonTab(container)")
    assert overview_fn_start != -1 and overview_fn_end != -1
    overview_code = content[overview_fn_start:overview_fn_end]

    # No outcome-distribution cards or recent-activity table in Overview
    assert "EMPIRICAL OUTCOME DISTRIBUTION" not in overview_code
    assert "RECENT RESEARCH ACTIVITY" not in overview_code
    assert "clean conforming" not in overview_code.lower()
    assert "defects detected" not in overview_code.lower()

    # No execution buttons in Overview
    assert "overview-replicate-btn" not in overview_code
    assert "Run New Experiment" not in overview_code
    assert "Run Benchmark Experiment" not in overview_code
    assert "api.runExperiment" not in overview_code

    # No oversized / promotional score presentation
    assert "Independent Oracle Detection" not in overview_code
    assert "80 / 80" not in overview_code
    assert "100.0%" not in overview_code

    # Overview must have navigation links to Benchmark and Experiments
    assert "overview-goto-benchmark-btn" in overview_code
    assert "overview-goto-experiments-btn" in overview_code

    # Must contain honest limitation notice
    assert "Results describe observed behavior on the evaluated candidates and tasks" in overview_code
    assert "do not establish universal software correctness" in overview_code

def test_benchmark_tab_execution_button_and_endpoint():
    research_js = ROOT_DIR / "frontend" / "js" / "views" / "research.js"
    content = research_js.read_text(encoding="utf-8")

    benchmark_fn_start = content.rfind("renderBenchmarkTab(container)")
    benchmark_fn_end = content.find("executeReferenceOracleBenchmark()")
    assert benchmark_fn_start != -1 and benchmark_fn_end != -1
    benchmark_code = content[benchmark_fn_start:benchmark_fn_end]

    # Button must be in Benchmark tab with exact label
    assert "Run Reference-Oracle Benchmark" in benchmark_code
    assert "benchmark-run-oracle-btn" in benchmark_code

    # Pre-execution explanation must explain corpus, oracle, and limitations
    assert "20 Curated Tasks (80 Mutants + 20 Clean Controls)" in benchmark_code
    assert "Independent executable specification" in benchmark_code
    assert "does not measure T1/T2/T3-G performance on arbitrary uploaded projects" in benchmark_code

    # Calls real endpoint /api/research/experiments/run via api.runExperiment
    assert "api.runExperiment('Reference-Oracle Benchmark Evaluation')" in content

def test_method_comparison_statistics_not_hardcoded_and_reports_missing_data():
    research_js = ROOT_DIR / "frontend" / "js" / "views" / "research.js"
    content = research_js.read_text(encoding="utf-8")

    method_fn_start = content.rfind("renderMethodComparisonTab(container)")
    method_fn_end = content.rfind("renderBenchmarkTab(container)")
    assert method_fn_start != -1 and method_fn_end != -1
    method_code = content[method_fn_start:method_fn_end]

    # No hardcoded statistics
    assert "3 / 3 (100.0%)" not in method_code
    assert "3 / 3" not in method_code
    assert "100.0%" not in method_code
    assert "0 / 1 (0.0%)" not in method_code

    # Honest missing data label for unbenchmarked active methods
    assert "Insufficient comparable evaluation data" in method_code

    # Explains missing evidence and bounds
    assert "A standardized batch evaluation of T1 across the 80 benchmark mutants has not been recorded" in method_code
    assert "Systematic Hypothesis exploration has not been batch-executed across the benchmark mutant suite" in method_code
    assert "SAT" in method_code and "Countermodel" in method_code
    assert "UNSAT" in method_code and "K=6 horizon" in method_code
    assert "does not prove unbounded code correctness without formal source correspondence proofs" in method_code
    assert "T3-L is an invariant generator, NOT an independent proof engine" in method_code

def test_outcome_categories_and_accounting_integrity():
    exp = run_benchmark_experiment(name="Outcome Accounting Integrity Check", task_ids=["SM-01"])
    m = exp["metrics"]

    # Verify meaningful distinctions and accounting
    assert m["known_defects_detected"] == 4
    assert m["known_defects_missed"] == 0
    assert m["clean_controls_conforming"] == 1
    assert m["clean_control_false_alarms"] == 0
    assert m["clean_controls_conforming"] != m["known_defects_detected"]

    # Edge cases
    assert m["timeouts"] == 0
    assert m["errors"] == 0
    assert m["unsupported_tasks"] == 0
    assert m["inconclusive_results"] == 0

def test_six_tabs_preservation():
    research_js = ROOT_DIR / "frontend" / "js" / "views" / "research.js"
    content = research_js.read_text(encoding="utf-8")

    expected_tabs = [
        'data-tab="overview"',
        'data-tab="method-comparison"',
        'data-tab="benchmark"',
        'data-tab="experiments"',
        'data-tab="formalizations"',
        'data-tab="reproducibility"',
    ]
    for tab in expected_tabs:
        assert tab in content, f"Tab {tab} must be preserved in subtabs bar"
