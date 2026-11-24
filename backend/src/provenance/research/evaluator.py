from __future__ import annotations
import math
import time
import uuid
from typing import Any
from pathlib import Path
from .corpus import list_benchmark_tasks, get_benchmark_task, get_task_mutants, get_corpus_summary
from .oracle import evaluate_against_oracle
from ..storage.db import record_experiment, get_experiment, list_experiments

def wilson_score_interval(successes: int, total: int, confidence: float = 0.95) -> tuple[float, float]:
    """Calculate the Wilson score confidence interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    # Z-value for confidence level (e.g., 1.96 for 95%)
    z = 1.95996 if confidence == 0.95 else 1.64485
    p_hat = successes / total
    denom = 1 + (z ** 2) / total
    center = (p_hat + (z ** 2) / (2 * total)) / denom
    margin = (z / denom) * math.sqrt((p_hat * (1 - p_hat) / total) + (z ** 2) / (4 * (total ** 2)))
    lower = max(0.0, center - margin)
    upper = min(1.0, center + margin)
    return (round(lower, 4), round(upper, 4))

def run_benchmark_experiment(
    name: str = "Independent Reference-Oracle Benchmark Evaluation",
    task_ids: list[str] | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    all_tasks = list_benchmark_tasks()
    if task_ids:
        tasks_to_run = [t for t in all_tasks if t["task_id"] in task_ids]
    else:
        tasks_to_run = all_tasks

    task_results = []
    total_mutants = 0
    detected_mutants = 0
    clean_controls_tested = 0
    clean_controls_passed = 0
    false_alarms = 0
    timeouts_count = 0
    errors_count = 0
    unsupported_count = 0
    inconclusive_count = 0
    domain_breakdown: dict[str, dict[str, int]] = {}

    for t in tasks_to_run:
        tid = t["task_id"]
        domain = t.get("domain", "general")
        if domain not in domain_breakdown:
            domain_breakdown[domain] = {"mutants": 0, "detected": 0, "clean": 0, "clean_passed": 0}

        # 1. Clean control evaluation via independent reference oracle
        clean_passed_flag = False
        try:
            clean_res = evaluate_against_oracle(tid, is_clean_control=True)
            clean_controls_tested += 1
            domain_breakdown[domain]["clean"] += 1
            if clean_res["label"] == "CORRECT":
                clean_controls_passed += 1
                domain_breakdown[domain]["clean_passed"] += 1
                clean_passed_flag = True
            else:
                false_alarms += 1
        except Exception as ex:
            errors_count += 1
            clean_controls_tested += 1
            false_alarms += 1

        # 2. Mutants evaluation via independent reference oracle
        mutants = get_task_mutants(tid)
        mutant_outcomes = []
        task_mutants_detected = 0

        for m in mutants:
            total_mutants += 1
            domain_breakdown[domain]["mutants"] += 1
            mid = m["mutant_id"]
            msource = m["source"]
            try:
                m_res = evaluate_against_oracle(tid, candidate_source=msource)
                if m_res["label"] == "FAULTY":
                    detected_mutants += 1
                    domain_breakdown[domain]["detected"] += 1
                    task_mutants_detected += 1
                    mutant_outcomes.append({"mutant_id": mid, "detected": True, "category": m.get("category", "")})
                else:
                    mutant_outcomes.append({"mutant_id": mid, "detected": False, "category": m.get("category", "")})
            except Exception as ex:
                errors_count += 1
                mutant_outcomes.append({"mutant_id": mid, "detected": False, "error": str(ex), "category": m.get("category", "")})

        task_results.append({
            "task_id": tid,
            "title": t.get("title", ""),
            "domain": domain,
            "clean_control_passed": clean_passed_flag,
            "mutants_total": len(mutants),
            "mutants_detected": task_mutants_detected,
            "mutant_outcomes": mutant_outcomes,
        })

    duration_s = time.perf_counter() - t0
    detection_rate = round(detected_mutants / total_mutants, 4) if total_mutants > 0 else 0.0
    detection_ci = wilson_score_interval(detected_mutants, total_mutants, 0.95)
    false_alarm_rate = round(false_alarms / clean_controls_tested, 4) if clean_controls_tested > 0 else 0.0

    metrics = {
        # Semantic attribution and scope
        "evaluation_procedure": "Independent Executable Oracle Ground-Truth Comparison",
        "is_active_method_metric": False,
        "active_methods_evaluated": [],
        "metric_semantic_scope": (
            "Measures mutant detection and false-alarm rate of the Independent Executable Oracle "
            "against the benchmark corpus. Does NOT measure active Workstation verification method "
            "(T1, T2, T3-G, T3-L) accuracy."
        ),
        # Explicit mutant detection metrics & denominators
        "total_tasks_evaluated": len(tasks_to_run),
        "total_mutants_evaluated": total_mutants,
        "mutant_denominator": total_mutants,
        "mutants_detected": detected_mutants,
        "known_defects_detected": detected_mutants,
        "known_defects_missed": total_mutants - detected_mutants,
        "oracle_mutant_detection_ratio": f"{detected_mutants}/{total_mutants}",
        "oracle_mutant_detection_rate": detection_rate,
        "detection_score_formatted": f"{detected_mutants}/{total_mutants}",
        "detection_rate": detection_rate,
        # Wilson score confidence bounds
        "detection_ci_95": detection_ci,
        "statistical_scope": (
            "Calculated using Wilson score interval with numerator = mutants_detected and "
            "denominator = total_mutants_evaluated. Valid exclusively for the finite sample of "
            "80 mutants in this curated benchmark; does not represent generalizable accuracy across "
            "arbitrary external software."
        ),
        # Explicit clean control metrics & denominators
        "clean_controls_tested": clean_controls_tested,
        "clean_control_denominator": clean_controls_tested,
        "clean_controls_passed": clean_controls_passed,
        "clean_controls_conforming": clean_controls_passed,
        "clean_control_score_formatted": f"{clean_controls_passed}/{clean_controls_tested}",
        "oracle_clean_control_score_formatted": f"{clean_controls_passed}/{clean_controls_tested}",
        "false_alarms": false_alarms,
        "clean_control_false_alarms": false_alarms,
        "oracle_false_alarm_ratio": f"{false_alarms}/{clean_controls_tested}",
        "oracle_false_alarm_rate": false_alarm_rate,
        "false_alarm_score_formatted": f"{false_alarms}/{clean_controls_tested}",
        "false_alarm_rate": false_alarm_rate,
        # Explicit edge outcome accounting
        "timeouts": timeouts_count,
        "errors": errors_count,
        "unsupported_tasks": unsupported_count,
        "inconclusive_results": inconclusive_count,
        # Breakdowns
        "domain_metrics": domain_breakdown,
        "duration_s": round(duration_s, 2),
        "scientific_integrity_notice": (
            "Benchmark metrics are measured against explicit finite mutant and task populations. "
            "A high benchmark score demonstrates empirical defect detection on this corpus, not an "
            "unbounded proof of general software correctness."
        ),
    }

    experiment_id = f"exp-{uuid.uuid4().hex[:12]}"
    config = {
        "name": name,
        "tasks_requested": [t["task_id"] for t in tasks_to_run],
        "is_historical": False,
        "reproducible": True,
        "evaluation_type": "oracle_conformance_evaluation",
        "oracle_type": "independent_executable_oracle",
        "active_methods_excluded": ["t1", "t2", "t3-g", "t3-l"],
    }

    record_experiment(
        experiment_id=experiment_id,
        name=name,
        config=config,
        results=task_results,
        metrics=metrics,
        status="completed",
        path=db_path
    )

    return {
        "experiment_id": experiment_id,
        "name": name,
        "config": config,
        "metrics": metrics,
        "results": task_results,
    }
