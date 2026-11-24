from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from ..config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS verification_runs (
    run_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    version TEXT NOT NULL,
    status TEXT NOT NULL,
    methods_json TEXT NOT NULL,
    fault_count INTEGER NOT NULL DEFAULT 0,
    summary_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS research_experiments (
    experiment_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    config_json TEXT NOT NULL,
    results_json TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

def db_path() -> Path:
    return get_settings().db_path

@contextmanager
def connect(path: Path | None = None):
    p = Path(path or db_path())
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p), timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db(path: Path | None = None) -> Path:
    p = Path(path or db_path())
    with connect(p) as conn:
        conn.execute("SELECT 1 FROM meta LIMIT 1")
    return p

def set_meta(key: str, value: str, path: Path | None = None) -> None:
    with connect(path) as conn:
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value)
        )

def get_meta(key: str, path: Path | None = None) -> str | None:
    with connect(path) as conn:
        cursor = conn.execute("SELECT value FROM meta WHERE key = ?", (key,))
        row = cursor.fetchone()
        return row["value"] if row else None

def record_run(
    run_id: str,
    project_id: str,
    version: str,
    status: str,
    methods: list[str],
    fault_count: int,
    summary: dict,
    path: Path | None = None
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with connect(path) as conn:
        conn.execute(
            """INSERT INTO verification_runs 
               (run_id, project_id, version, status, methods_json, fault_count, summary_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (run_id, project_id, version, status, json.dumps(methods), fault_count, json.dumps(summary), now)
        )

def get_run(run_id: str, path: Path | None = None) -> dict | None:
    with connect(path) as conn:
        cursor = conn.execute("SELECT * FROM verification_runs WHERE run_id = ?", (run_id,))
        row = cursor.fetchone()
        if not row:
            return None
        summary = json.loads(row["summary_json"])
        duration = summary.get("pipeline_duration_s") or summary.get("total_duration_s") or summary.get("duration_s", 0.0)
        return {
            "run_id": row["run_id"],
            "project_id": row["project_id"],
            "version": row["version"],
            "candidate_version": row["version"],
            "candidate_id": f"{row['project_id']}-v{row['version']}",
            "status": row["status"],
            "methods": json.loads(row["methods_json"]),
            "fault_count": row["fault_count"],
            "duration_s": round(float(duration), 3) if duration else 0.0,
            "summary": summary,
            "created_at": row["created_at"],
            "timestamp": row["created_at"],
        }

def list_runs(project_id: str | None = None, path: Path | None = None) -> list[dict]:
    with connect(path) as conn:
        if project_id:
            cursor = conn.execute(
                "SELECT * FROM verification_runs WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,)
            )
        else:
            cursor = conn.execute("SELECT * FROM verification_runs ORDER BY created_at DESC")
        rows = cursor.fetchall()
        runs = []
        for r in rows:
            summary = json.loads(r["summary_json"])
            duration = summary.get("pipeline_duration_s") or summary.get("total_duration_s") or summary.get("duration_s", 0.0)
            runs.append({
                "run_id": r["run_id"],
                "project_id": r["project_id"],
                "version": r["version"],
                "candidate_version": r["version"],
                "candidate_id": f"{r['project_id']}-v{r['version']}",
                "status": r["status"],
                "methods": json.loads(r["methods_json"]),
                "fault_count": r["fault_count"],
                "duration_s": round(float(duration), 3) if duration else 0.0,
                "summary": summary,
                "created_at": r["created_at"],
                "timestamp": r["created_at"],
            })
        return runs

def record_experiment(
    experiment_id: str,
    name: str,
    config: dict,
    results: list[dict],
    metrics: dict,
    status: str = "completed",
    path: Path | None = None
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with connect(path) as conn:
        conn.execute(
            """INSERT INTO research_experiments 
               (experiment_id, name, config_json, results_json, metrics_json, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (experiment_id, name, json.dumps(config), json.dumps(results), json.dumps(metrics), status, now)
        )

def get_experiment(experiment_id: str, path: Path | None = None) -> dict | None:
    with connect(path) as conn:
        cursor = conn.execute("SELECT * FROM research_experiments WHERE experiment_id = ?", (experiment_id,))
        row = cursor.fetchone()
        if not row:
            return None
        return {
            "experiment_id": row["experiment_id"],
            "id": row["experiment_id"],
            "name": row["name"],
            "config": json.loads(row["config_json"]),
            "results": json.loads(row["results_json"]),
            "metrics": json.loads(row["metrics_json"]),
            "status": row["status"],
            "created_at": row["created_at"],
            "timestamp": row["created_at"],
        }

def list_experiments(path: Path | None = None) -> list[dict]:
    with connect(path) as conn:
        cursor = conn.execute("SELECT experiment_id, name, status, metrics_json, created_at FROM research_experiments ORDER BY created_at DESC")
        rows = cursor.fetchall()
        return [
            {
                "experiment_id": r["experiment_id"],
                "id": r["experiment_id"],
                "name": r["name"],
                "status": r["status"],
                "metrics": json.loads(r["metrics_json"]),
                "created_at": r["created_at"],
                "timestamp": r["created_at"],
            }
            for r in rows
        ]
