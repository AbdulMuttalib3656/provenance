"""Run one benchmark case with one method. Invoked in a sandboxed subprocess by run.py.

Usage: python -m benchmarks.worker <task_id> <variant> <examples|properties>
Prints one line: RESULT:{"detected": bool, "reason": str, "check_seconds": float}
"""
from __future__ import annotations

import builtins
import json
import sys
import time

from hypothesis import HealthCheck, settings

from benchmarks.dataset import Raises, get_task, variant_source

# Fixed, derandomized Hypothesis budget so every run explores the same inputs.
settings.register_profile(
    "bench",
    max_examples=200,
    derandomize=True,
    database=None,
    deadline=None,
    suppress_health_check=list(HealthCheck),
)
settings.load_profile("bench")


def _load(task, variant):
    scope: dict = {}
    exec(compile(variant_source(task, variant), f"<{task.id}:{variant}>", "exec"), scope)
    return scope[task.entry]


def run_examples(task, f) -> tuple[bool, str]:
    for args, expected in task.examples:
        try:
            got = f(*args)
        except Exception as e:  # noqa: BLE001 - any crash is a detected defect
            if isinstance(expected, Raises) and isinstance(e, expected.exc):
                continue
            return True, f"{task.entry}{args} raised {type(e).__name__}: {e}"
        if isinstance(expected, Raises):
            return True, f"{task.entry}{args} returned {got!r}, expected {expected!r}"
        if got != expected or type(got) is not type(expected) and not _numeric_equal(got, expected):
            return True, f"{task.entry}{args} returned {got!r}, expected {expected!r}"
    return False, f"{len(task.examples)} examples passed"


def _numeric_equal(a, b) -> bool:
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and a == b


def _describe_failure(e: BaseException) -> str:
    """'<falsifying input> -> <assertion>' using the example Hypothesis attaches to the error."""
    group_type = getattr(builtins, "BaseExceptionGroup", ())  # Python 3.11+
    if isinstance(e, group_type) and e.exceptions:
        e = e.exceptions[0]  # several distinct failures: report the first
    prefixes = ("Falsifying example:", "Failing test case:")  # label differs across Hypothesis versions
    notes = [n for n in getattr(e, "__notes__", []) if n.startswith(prefixes)]
    example = ""
    if notes:
        text = notes[0].split(":", 1)[1]
        example = " ".join(text.split()).replace("( ", "(").replace(", )", ")").replace(" )", ")")
    message = str(e).strip().splitlines()[0][:120] if str(e).strip() else ""
    detail = f"{type(e).__name__}: {message}" if message else type(e).__name__
    return f"{example} -> {detail}" if example else detail


def run_properties(task, f) -> tuple[bool, str]:
    try:
        task.properties(f)
    except Exception as e:  # noqa: BLE001 - Hypothesis re-raises the shrunk failure
        return True, _describe_failure(e)
    return False, "all properties held for 200 generated inputs each"


def main() -> None:
    task_id, variant, method = sys.argv[1:4]
    task = get_task(task_id)
    t0 = time.perf_counter()
    try:
        f = _load(task, variant)
        detected, reason = (run_examples if method == "examples" else run_properties)(task, f)
    except Exception as e:  # noqa: BLE001 - a candidate that fails to load is a detected defect
        detected, reason = True, f"candidate failed to load: {type(e).__name__}: {e}"
    out = {"detected": detected, "reason": reason, "check_seconds": round(time.perf_counter() - t0, 4)}
    print("RESULT:" + json.dumps(out))


if __name__ == "__main__":
    main()
