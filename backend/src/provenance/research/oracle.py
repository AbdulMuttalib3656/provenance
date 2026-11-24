from __future__ import annotations
import inspect
from typing import Any, Callable
from .corpus import get_benchmark_task, get_task_mutants

class OracleEvaluationError(Exception):
    pass

def compile_function(source_code: str, fn_name: str = "f") -> Callable[..., Any]:
    scope: dict[str, Any] = {}
    try:
        exec(source_code, scope)
    except Exception as e:
        raise OracleEvaluationError(f"Compilation error in source: {e}") from e
    fn = scope.get(fn_name)
    if not callable(fn):
        raise OracleEvaluationError(f"Function '{fn_name}' not found or not callable in provided source")
    return fn

def evaluate_against_oracle(
    task_id: str,
    candidate_source: str | None = None,
    is_clean_control: bool = False,
    test_inputs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    task = get_benchmark_task(task_id)
    if not task:
        raise OracleEvaluationError(f"Task '{task_id}' does not exist in benchmark corpus")

    # Load ground truth clean implementation
    clean_code = task.get("correct_implementation")
    if not clean_code:
        raise OracleEvaluationError(f"Task '{task_id}' has no correct_implementation")

    clean_fn = compile_function(clean_code, "f")

    if is_clean_control:
        target_fn = clean_fn
        label_target = "clean_control"
    elif candidate_source:
        target_fn = compile_function(candidate_source, "f")
        label_target = "candidate"
    else:
        raise OracleEvaluationError("Either candidate_source or is_clean_control=True must be provided")

    # Gather test inputs:
    # Use task mutants counterexamples + any provided inputs
    inputs_to_test: list[dict[str, Any]] = []
    if test_inputs:
        inputs_to_test.extend(test_inputs)

    # Automatically include all verified oracle counterexamples for this task
    mutants = get_task_mutants(task_id)
    for m in mutants:
        oracle_info = m.get("oracle", {})
        cex = oracle_info.get("counterexample", {})
        inp = cex.get("input")
        if inp and inp not in inputs_to_test:
            inputs_to_test.append(inp)

    # Evaluate across inputs
    mismatches: list[dict[str, Any]] = []
    total_tests = 0

    for inp in inputs_to_test:
        total_tests += 1
        try:
            expected = clean_fn(**inp)
            actual = target_fn(**inp)
            if actual != expected:
                mismatches.append({
                    "input": inp,
                    "expected": expected,
                    "actual": actual,
                })
        except Exception as e:
            mismatches.append({
                "input": inp,
                "error": f"{type(e).__name__}: {e}",
            })

    is_faulty = len(mismatches) > 0
    first_cex = mismatches[0] if is_faulty else None

    return {
        "task_id": task_id,
        "evaluation_target": label_target,
        "label": "FAULTY" if is_faulty else "CORRECT",
        "total_inputs_evaluated": total_tests,
        "mismatch_count": len(mismatches),
        "counterexample": first_cex,
        "oracle_type": "independent_executable_oracle",
        "independence_statement": (
            "Oracle expected outputs are independently specified from the ground-truth specification "
            "and are NOT derived from the candidate or mutant under evaluation."
        ),
    }


ORACLE_TIMEOUT_S = 15

_WORKER = """
import json, sys
from provenance.research.oracle import evaluate_against_oracle, OracleEvaluationError
with open(sys.argv[1], encoding="utf-8") as fh:
    req = json.load(fh)
marker = sys.argv[2]
try:
    out = {"ok": True, "result": evaluate_against_oracle(**req)}
except OracleEvaluationError as e:
    out = {"ok": False, "error": str(e)}
print(marker + json.dumps(out, default=repr))
"""


def evaluate_against_oracle_isolated(
    task_id: str,
    candidate_source: str | None = None,
    is_clean_control: bool = False,
    test_inputs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run evaluate_against_oracle in a sandboxed subprocess with a timeout.

    Candidate source is untrusted, so it must never be exec'd in the API process.
    """
    import json
    import secrets
    import sys
    import tempfile
    from pathlib import Path

    from ..config import ROOT_DIR
    from ..security.sandbox import run_isolated_command

    marker = f"PROVENANCE_ORACLE_{secrets.token_hex(16)}:"
    request = {
        "task_id": task_id,
        "candidate_source": candidate_source,
        "is_clean_control": is_clean_control,
        "test_inputs": test_inputs,
    }
    with tempfile.TemporaryDirectory(prefix="provenance-oracle-") as tmp:
        req_path = Path(tmp) / "request.json"
        req_path.write_text(json.dumps(request), encoding="utf-8")
        backend_src = str(ROOT_DIR / "backend" / "src")
        try:
            proc = run_isolated_command(
                [sys.executable, "-c", _WORKER, str(req_path), marker],
                cwd=tmp,
                timeout_s=ORACLE_TIMEOUT_S,
                extra_env={"PYTHONPATH": backend_src},
            )
        except TimeoutError as e:
            raise OracleEvaluationError(f"Oracle evaluation timed out after {ORACLE_TIMEOUT_S}s") from e

    lines = [ln for ln in proc.stdout.splitlines() if ln.startswith(marker)]
    if proc.returncode != 0 or not lines:
        detail = (proc.stderr or proc.stdout).strip().splitlines()[-1:] or ["no output"]
        raise OracleEvaluationError(f"Oracle evaluation failed: {detail[0][:300]}")
    payload = json.loads(lines[-1][len(marker):])
    if not payload.get("ok"):
        raise OracleEvaluationError(payload.get("error", "Oracle evaluation failed"))
    return payload["result"]
