"""Run the PROVENANCE benchmark and write benchmarks/results/results.json and benchmarks/RESULTS.md.

    python -m benchmarks.run                 # offline: replay cached LLM verdicts (default, free)
    python -m benchmarks.run --llm live      # call Groq for verdicts missing from the cache
    python -m benchmarks.run --llm off       # skip the LLM baseline entirely

Each (case, method) pair runs in PROVENANCE's subprocess sandbox
(provenance.security.sandbox.run_isolated_command), the same boundary T1 and T2 use.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT))

from benchmarks import llm_judge, llm_tests  # noqa: E402
from benchmarks.dataset import all_cases, variant_source  # noqa: E402
from provenance.security.sandbox import run_isolated_command  # noqa: E402

RESULTS_DIR = Path(__file__).resolve().parent / "results"
SANDBOX_METHODS = ("examples", "properties")


def run_sandboxed(task_id: str, variant: str, method: str, *extra: str) -> dict:
    t0 = time.perf_counter()
    try:
        proc = run_isolated_command(
            [sys.executable, "-m", "benchmarks.worker", task_id, variant, method, *extra],
            cwd=ROOT,
            timeout_s=120,
            extra_env={"PYTHONPATH": str(ROOT)},
        )
    except TimeoutError:
        return {"detected": True, "reason": "timed out", "check_seconds": None,
                "wall_seconds": round(time.perf_counter() - t0, 3)}
    wall = round(time.perf_counter() - t0, 3)
    lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("RESULT:")]
    if proc.returncode != 0 or not lines:
        raise RuntimeError(f"worker failed for {task_id}/{variant}/{method}: {proc.stderr[-500:]}")
    out = json.loads(lines[-1][len("RESULT:"):])
    out["wall_seconds"] = wall
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--llm", choices=("offline", "live", "off"), default="offline")
    parser.add_argument("--model", default=None, help="LLM model id (defaults to LLM_MODEL from settings)")
    args = parser.parse_args(argv)

    from provenance.config import get_settings

    settings = get_settings()
    model = args.model or settings.llm_model
    api_key = settings.groq_api_key
    if args.llm == "live" and not api_key:
        parser.error("--llm live needs GROQ_API_KEY in the environment or .env")

    cache = llm_judge.load_cache()
    cases = all_cases()

    # One LLM-written suite per task, generated from the spec only and reused for every variant.
    suites: dict[str, Path | None] = {}
    suite_meta: dict[str, dict | None] = {}
    if args.llm != "off":
        tests_cache = llm_tests.load_cache()
        suite_dir = Path(tempfile.mkdtemp(prefix="provenance-llm-suites-"))
        for task in {t.id: t for t, _ in cases}.values():
            gen = llm_tests.generate(task.spec, task.entry, model, args.llm, api_key, tests_cache)
            if gen is not None and not gen["cached"]:
                llm_tests.save_cache(tests_cache)
                time.sleep(2.0)
            suite_meta[task.id] = gen
            if gen is not None and gen.get("code"):
                path = suite_dir / f"{task.id}.py"
                path.write_text(gen["code"], encoding="utf-8")
                suites[task.id] = path
            else:
                suites[task.id] = None
    rows = []
    for i, (task, variant) in enumerate(cases, 1):
        row = {
            "task": task.id,
            "variant": variant,
            "buggy": variant != "correct",
        }
        for method in SANDBOX_METHODS:
            row[method] = run_sandboxed(task.id, variant, method)
        if args.llm != "off":
            suite = suites.get(task.id)
            meta = suite_meta.get(task.id)
            if suite is not None:
                row["llm_tests"] = run_sandboxed(task.id, variant, "llm_tests", str(suite))
                row["llm_tests"]["generation_latency_s"] = meta.get("latency_s")
            elif meta is not None:
                # The model replied without usable tests: a broken suite, not a detection.
                row["llm_tests"] = {"detected": False, "reason": "model returned no tests", "suite_error": True,
                                    "check_seconds": None, "wall_seconds": None}
            else:
                row["llm_tests"] = None
        if args.llm != "off":
            verdict = llm_judge.judge(task.spec, variant_source(task, variant), model, args.llm, api_key, cache)
            if verdict is not None:
                # An unparseable reply is not a flag; it is counted separately in the report.
                verdict["detected"] = verdict["verdict"] == "buggy"
                if not verdict["cached"]:
                    llm_judge.save_cache(cache)
                    time.sleep(2.0)  # stay under free-tier rate limits
            row["llm"] = verdict
        rows.append(row)
        print(f"[{i:>3}/{len(cases)}] {task.id:<22} {variant:<30} "
              f"examples={'X' if row['examples']['detected'] else '.'} "
              f"properties={'X' if row['properties']['detected'] else '.'} "
              f"llm_tests={_mark(row.get('llm_tests'))} "
              f"llm={_llm_mark(row.get('llm'))}")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "hypothesis_examples_per_property": 200,
        "llm_mode": args.llm,
        "llm_model": model if args.llm != "off" else None,
        "cases": rows,
    }
    with open(RESULTS_DIR / "results.json", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(results, indent=2) + "\n")

    from benchmarks.report import write_report

    path = write_report(results)
    print(f"wrote {RESULTS_DIR / 'results.json'} and {path}")
    return 0


def _mark(v: dict | None) -> str:
    return "-" if v is None else ("X" if v["detected"] else ".")


def _llm_mark(v: dict | None) -> str:
    if v is None:
        return "-"
    if v["verdict"] is None:
        return "?"
    return "X" if v["detected"] else "."


if __name__ == "__main__":
    raise SystemExit(main())
