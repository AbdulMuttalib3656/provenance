"""Baseline: unit tests written by an LLM from the spec alone.

The model never sees the candidate code. One pytest suite is generated per task and run unchanged
against the correct version and every buggy version, so a failure on the correct version counts as
a false alarm. Suites are cached in benchmarks/cache/llm_tests.json for offline replays.
"""
from __future__ import annotations

import re
import time

from benchmarks.llm_judge import ask_groq_messages, cache_key_for, load_json, save_json

CACHE_FILE = "llm_tests.json"

SYSTEM_PROMPT = (
    "You are a careful Python developer writing pytest unit tests from a specification, before "
    "seeing any implementation. Cover normal cases, boundaries and edge cases the spec implies. "
    "Reply with a single ```python code block and nothing else."
)


def build_prompt(spec: str, entry: str) -> str:
    return (
        f"Specification:\n{spec}\n\n"
        f"Write pytest tests for `{entry}`. The function is already defined in the same module: do not "
        f"import it, do not redefine it and do not write an implementation. Use plain `def test_...():` "
        f"functions (pytest.raises and pytest.mark.parametrize are fine). Import anything else you need "
        f"(pytest, math). Aim for 8-15 focused tests."
    )


def extract_code(text: str) -> str | None:
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.DOTALL)
    code = max(blocks, key=len) if blocks else text
    return code.strip() + "\n" if "def test_" in code else None


def load_cache() -> dict:
    return load_json(CACHE_FILE)


def save_cache(cache: dict) -> None:
    save_json(CACHE_FILE, cache)


def generate(spec: str, entry: str, model: str, mode: str, api_key: str | None, cache: dict) -> dict | None:
    """Return {"code", "latency_s", "cached"} or None when unavailable offline."""
    prompt = build_prompt(spec, entry)
    key = cache_key_for(model, SYSTEM_PROMPT, prompt)
    if key in cache:
        return {**cache[key], "cached": True}
    if mode != "live" or not api_key:
        return None
    t0 = time.perf_counter()
    raw = ask_groq_messages(api_key, model, SYSTEM_PROMPT, prompt)
    latency = round(time.perf_counter() - t0, 3)
    entry_data = {"model": model, "code": extract_code(raw), "latency_s": latency}
    cache[key] = entry_data
    return {**entry_data, "cached": False}
