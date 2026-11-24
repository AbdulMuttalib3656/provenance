"""Benchmark dataset: small Python functions with a spec, a correct version and buggy versions.

Each task gives:
- ``spec``: the natural-language contract handed to every method (and to the LLM judge)
- ``entry``: the function name the candidate must define
- ``correct``: a reference implementation that satisfies the spec
- ``bugs``: buggy variants, each written to mimic a mistake common in generated code
- ``examples``: the worked examples from the spec; they are the "plain unit tests" baseline
- ``properties``: spec-level Hypothesis properties; they are what PROVENANCE T2 adds

Candidates are stored as source strings and only ever executed in the sandboxed worker.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


class Raises:
    """Marker for an example whose expected outcome is an exception."""

    def __init__(self, exc: type[BaseException]):
        self.exc = exc

    def __repr__(self) -> str:
        return f"raises {self.exc.__name__}"


@dataclass(frozen=True)
class Task:
    id: str
    entry: str
    spec: str
    correct: str
    bugs: dict[str, str]
    examples: list[tuple[tuple[Any, ...], Any]]
    properties: Callable[[Callable[..., Any]], None]
    bug_notes: dict[str, str] = field(default_factory=dict)


def all_tasks() -> list[Task]:
    from . import tasks_collections, tasks_domain, tasks_numeric, tasks_text

    tasks: list[Task] = []
    for mod in (tasks_numeric, tasks_collections, tasks_text, tasks_domain):
        tasks.extend(mod.TASKS)
    ids = [t.id for t in tasks]
    assert len(ids) == len(set(ids)), "duplicate task ids"
    return tasks


def get_task(task_id: str) -> Task:
    for t in all_tasks():
        if t.id == task_id:
            return t
    raise KeyError(task_id)


def all_cases() -> list[tuple[Task, str]]:
    """(task, variant) pairs; variant is 'correct' or a bug name."""
    cases: list[tuple[Task, str]] = []
    for t in all_tasks():
        cases.append((t, "correct"))
        cases.extend((t, b) for b in t.bugs)
    return cases


def variant_source(task: Task, variant: str) -> str:
    return task.correct if variant == "correct" else task.bugs[variant]
