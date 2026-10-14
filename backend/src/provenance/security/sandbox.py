from __future__ import annotations
import os
import subprocess
from pathlib import Path

class SecurityViolationError(Exception):
    pass

SENSITIVE_ENV_VARS = [
    "GROQ_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "AWS_SECRET_ACCESS_KEY",
    "GITHUB_TOKEN",
]

def sanitize_environment(base_env: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(base_env if base_env is not None else os.environ)
    for var in SENSITIVE_ENV_VARS:
        env.pop(var, None)
    return env

def validate_safe_path(target_path: Path | str, base_dir: Path | str) -> Path:
    target_str = str(target_path)
    if "\0" in target_str:
        raise SecurityViolationError("Null byte injection detected in path")
    try:
        base = Path(base_dir).resolve()
        p = Path(target_str)
        target = p.resolve() if p.is_absolute() else (base / p).resolve()
        if not target.is_relative_to(base):
            raise SecurityViolationError(f"Path traversal blocked: '{target_str}' escapes '{base}'")
        return target
    except ValueError as e:
        raise SecurityViolationError(f"Invalid path: {e}") from e

def run_isolated_command(
    args: list[str],
    cwd: Path | str,
    timeout_s: int = 60,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    cwd_path = Path(cwd).resolve()
    if not cwd_path.is_dir():
        raise SecurityViolationError(f"Invalid working directory: '{cwd}'")
    
    env = sanitize_environment()
    if extra_env:
        env.update(extra_env)
        
    try:
        return subprocess.run(
            args,
            cwd=str(cwd_path),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
            env=env,
        )
    except subprocess.TimeoutExpired as e:
        raise TimeoutError(f"Execution timed out after {timeout_s} seconds") from e
