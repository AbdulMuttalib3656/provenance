"""The benchmark dataset must be internally consistent before its numbers mean anything."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from benchmarks import worker  # noqa: E402
from benchmarks.dataset import all_cases, all_tasks  # noqa: E402


def test_dataset_size_and_shape():
    tasks = all_tasks()
    cases = all_cases()
    assert len(tasks) >= 20
    assert 60 <= len(cases) <= 100
    for t in tasks:
        assert t.bugs, f"{t.id} has no buggy variants"
        assert t.examples, f"{t.id} has no spec examples"
        assert t.entry in t.correct


@pytest.mark.parametrize("task", all_tasks(), ids=lambda t: t.id)
def test_correct_version_passes_examples_and_properties(task):
    f = worker._load(task, "correct")
    assert worker.run_examples(task, f) == (False, f"{len(task.examples)} examples passed")
    detected, reason = worker.run_properties(task, f)
    assert not detected, reason


@pytest.mark.parametrize("task", all_tasks(), ids=lambda t: t.id)
def test_buggy_versions_differ_from_correct(task):
    for name, src in task.bugs.items():
        assert src.strip() != task.correct.strip(), f"{task.id}/{name} is identical to the correct version"


def test_report_renders_from_minimal_results():
    from benchmarks.report import render

    row = {
        "task": "t", "variant": "correct", "buggy": False,
        "examples": {"detected": False, "reason": "", "check_seconds": 0.0, "wall_seconds": 0.5},
        "properties": {"detected": False, "reason": "", "check_seconds": 0.1, "wall_seconds": 0.6},
        "llm": None,
    }
    bug = dict(row, variant="b", buggy=True, properties={**row["properties"], "detected": True, "reason": "x"})
    text = render({
        "generated_at": "now", "python": "3", "platform": "p", "hypothesis_examples_per_property": 200,
        "llm_mode": "off", "llm_model": None, "cases": [row, bug],
    })
    assert "| Hypothesis properties only (T2) | 1/1 |" in text
    assert "| LLM-only judge | not run |" in text
