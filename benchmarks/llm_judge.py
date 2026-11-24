"""LLM-only baseline: ask a model whether the code meets the spec.

Responses are cached in benchmarks/cache/llm_judge.json keyed by a hash of the model and prompt,
so the default offline mode replays them without network access or cost.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parent / "cache"
CACHE_PATH = CACHE_DIR / "llm_judge.json"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

SYSTEM_PROMPT = (
    "You review Python code against a specification. Decide whether the code satisfies the "
    "specification for every valid input. Reply with JSON only, no prose: "
    '{"verdict": "correct" or "buggy", "reason": "<one sentence>"}'
)


def build_prompt(spec: str, code: str) -> str:
    return f"Specification:\n{spec}\n\nCode:\n```python\n{code}```"


def cache_key_for(model: str, system: str, prompt: str) -> str:
    return hashlib.sha256(f"{model}\n{system}\n{prompt}".encode()).hexdigest()[:20]


def cache_key(model: str, prompt: str) -> str:
    return cache_key_for(model, SYSTEM_PROMPT, prompt)


def load_json(name: str) -> dict:
    path = CACHE_DIR / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def save_json(name: str, data: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with open(CACHE_DIR / name, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(data, indent=2, sort_keys=True) + "\n")


def load_cache() -> dict:
    return load_json(CACHE_PATH.name)


def save_cache(cache: dict) -> None:
    save_json(CACHE_PATH.name, cache)


def parse_verdict(text: str) -> tuple[str | None, str]:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            verdict = str(data.get("verdict", "")).strip().lower()
            if verdict in ("correct", "buggy"):
                return verdict, str(data.get("reason", ""))[:300]
        except ValueError:
            pass
    lowered = text.lower()
    if "buggy" in lowered and "correct" not in lowered:
        return "buggy", text[:300]
    if "correct" in lowered and "buggy" not in lowered:
        return "correct", text[:300]
    return None, text[:300]


def ask_groq(api_key: str, model: str, prompt: str, retries: int = 4) -> str:
    return ask_groq_messages(api_key, model, SYSTEM_PROMPT, prompt, retries)


def ask_groq_messages(api_key: str, model: str, system: str, prompt: str, retries: int = 4) -> str:
    body = json.dumps({
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }).encode()
    req = urllib.request.Request(
        GROQ_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "provenance-benchmark/1.0",
        },
    )
    delay = 5.0
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode())
            return data["choices"][0]["message"]["content"] or ""
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries:
                time.sleep(delay)
                delay *= 2
                continue
            raise RuntimeError(f"Groq API returned HTTP {e.code}") from None
    raise RuntimeError("Groq API retries exhausted")


def judge(spec: str, code: str, model: str, mode: str, api_key: str | None, cache: dict) -> dict | None:
    """Return {"verdict", "reason", "cached"} or None when the verdict is unavailable offline."""
    prompt = build_prompt(spec, code)
    key = cache_key(model, prompt)
    if key in cache:
        entry = cache[key]
        return {"verdict": entry["verdict"], "reason": entry["reason"], "cached": True,
                "latency_s": entry.get("latency_s")}
    if mode != "live" or not api_key:
        return None
    t0 = time.perf_counter()
    raw = ask_groq(api_key, model, prompt)
    latency = round(time.perf_counter() - t0, 3)
    verdict, reason = parse_verdict(raw)
    cache[key] = {"model": model, "verdict": verdict, "reason": reason, "latency_s": latency}
    return {"verdict": verdict, "reason": reason, "cached": False, "latency_s": latency}
