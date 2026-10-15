from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from ..config import ROOT_DIR

def get_benchmark_dir() -> Path:
    return ROOT_DIR / "research" / "benchmark"

def get_manifest() -> dict[str, Any]:
    p = get_benchmark_dir() / "manifest.json"
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))

def list_benchmark_tasks() -> list[dict[str, Any]]:
    tasks_dir = get_benchmark_dir() / "tasks"
    if not tasks_dir.is_dir():
        return []
    tasks = []
    for f in sorted(tasks_dir.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            tasks.append({
                "task_id": data.get("task_id", f.stem),
                "title": data.get("title", ""),
                "domain": data.get("domain", ""),
                "domain_size": data.get("domain_size", 0),
                "properties_count": len(data.get("properties", [])),
                "bounds": data.get("bounds", {}),
                "output_encoding": data.get("output_encoding", ""),
            })
        except Exception:
            continue
    return tasks

def get_benchmark_task(task_id: str) -> dict[str, Any] | None:
    p = get_benchmark_dir() / "tasks" / f"{task_id}.json"
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        # Attach mutant count if available
        mutants = get_task_mutants(task_id)
        data["mutant_count"] = len(mutants)
        return data
    except Exception:
        return None

def get_task_mutants(task_id: str) -> list[dict[str, Any]]:
    p = get_benchmark_dir() / "mutants" / f"{task_id}.json"
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data.get("mutants", [])
    except Exception:
        return []

def get_corpus_summary() -> dict[str, Any]:
    tasks = list_benchmark_tasks()
    manifest = get_manifest()
    by_domain: dict[str, int] = {}
    total_domain_space = 0
    total_mutants = 0
    for t in tasks:
        d = t.get("domain", "unknown")
        by_domain[d] = by_domain.get(d, 0) + 1
        total_domain_space += t.get("domain_size", 0)
        total_mutants += len(get_task_mutants(t["task_id"]))

    return {
        "benchmark_version": manifest.get("benchmark_version", "1.0"),
        "task_count": len(tasks),
        "total_mutants": total_mutants,
        "clean_controls_count": len(tasks),
        "by_domain": by_domain,
        "total_domain_space": total_domain_space,
        "content_hash": manifest.get("content_hash", ""),
    }
