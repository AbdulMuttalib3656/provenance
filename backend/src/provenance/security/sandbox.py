"""PROVENANCE Subprocess Execution Boundary & Security Isolation Module.

IMPORTANT SECURITY NOTICE & BOUNDARY LIMITATIONS:
Subprocess execution provides process boundary, execution timeout watchdog,
output character buffering, and environment variable sanitization.
It is NOT a complete operating-system or hardware virtualization security sandbox
(such as Docker containers, gVisor, or Firecracker microVMs).

Sanitizing environment variables strips known credentials and tokens, but does
not prevent all access to host system resources (such as permitted filesystem reads
or local socket creation permitted by the host OS).

For hostile or untrusted multi-tenant code execution, a dedicated containerized
or microVM isolation boundary with dropped capabilities, read-only root filesystems,
and strict network namespace segregation is required.
"""
from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path


class SecurityViolationError(Exception):
    pass

SENSITIVE_ENV_VARS = [
    "GROQ_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "AWS_SECRET_ACCESS_KEY",
    "GITHUB_TOKEN",
    "PROVENANCE_SECRET_KEY",
]

MAX_BOUNDED_OUTPUT_CHARS = 250_000  # ~250 KB character limit

_SENSITIVE_NAME = re.compile(
    r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|DATABASE_URL|DSN)", re.IGNORECASE
)

def sanitize_environment(base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Sanitize environment variables to prevent accidental credential leakage.
    
    Removes known API keys and tokens. Does not guarantee complete host resource isolation.
    """
    env = dict(base_env if base_env is not None else os.environ)
    for var in SENSITIVE_ENV_VARS:
        env.pop(var, None)
    # Also drop anything whose name looks like a credential, so new providers
    # (GEMINI_API_KEY, SECRET_KEY, DATABASE_URL, ...) are covered without listing them.
    for var in list(env):
        if _SENSITIVE_NAME.search(var):
            env.pop(var, None)
    return env

def validate_safe_path(target_path: Path | str, base_dir: Path | str) -> Path:
    """Validate that target_path resides strictly within base_dir.
    
    Rejects null bytes, path traversal attempts (..), and symlink escapes.
    """
    target_str = str(target_path)
    if "\x00" in target_str or chr(0) in target_str:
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

def _kill_process_tree(proc: subprocess.Popen) -> None:
    """Safely terminate a process and all its child processes across platforms."""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                check=False
            )
        else:
            # The child was started in its own session, so its pid is the group id.
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass

def run_isolated_command(
    args: list[str],
    cwd: Path | str,
    timeout_s: int = 60,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute command in an isolated subprocess with watchdog and output budgeting.
    
    Ensures:
    1. Candidate code is never executed inside the main server process.
    2. Execution is bounded by timeout_s; kills process tree on expiration.
    3. Stdout and stderr are capped to MAX_BOUNDED_OUTPUT_CHARS to prevent memory exhaustion.
    4. Sensitive credentials are stripped from the child environment.
    """
    cwd_path = Path(cwd).resolve()
    if not cwd_path.is_dir():
        raise SecurityViolationError(f"Invalid working directory: '{cwd}'")
    
    env = sanitize_environment()
    if extra_env:
        env.update(extra_env)

    # Use Popen and stream output in chunks up to MAX_BOUNDED_OUTPUT_CHARS
    # This prevents unbounded in-memory output capture from exhausting system RAM.
    proc = subprocess.Popen(
        args,
        cwd=str(cwd_path),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        env=env,
        bufsize=0,  # unbuffered binary
        start_new_session=(sys.platform != "win32"),
    )

    stdout_chunks: list[bytes] = []
    stderr_chunks: list[bytes] = []
    stdout_bytes_collected = 0
    stderr_bytes_collected = 0
    stdout_truncated = False
    stderr_truncated = False

    max_bytes = MAX_BOUNDED_OUTPUT_CHARS * 2  # UTF-8 byte budget

    def reader(stream, chunks, is_stdout):
        nonlocal stdout_bytes_collected, stderr_bytes_collected
        nonlocal stdout_truncated, stderr_truncated
        try:
            while True:
                chunk = stream.read(4096)
                if not chunk:
                    break
                if is_stdout:
                    if stdout_bytes_collected < max_bytes:
                        allowed = max_bytes - stdout_bytes_collected
                        chunks.append(chunk[:allowed])
                        stdout_bytes_collected += len(chunk[:allowed])
                        if len(chunk) > allowed:
                            stdout_truncated = True
                    else:
                        stdout_truncated = True
                else:
                    if stderr_bytes_collected < max_bytes:
                        allowed = max_bytes - stderr_bytes_collected
                        chunks.append(chunk[:allowed])
                        stderr_bytes_collected += len(chunk[:allowed])
                        if len(chunk) > allowed:
                            stderr_truncated = True
                    else:
                        stderr_truncated = True
        except Exception:
            pass
        finally:
            try:
                stream.close()
            except Exception:
                pass

    t_stdout = threading.Thread(target=reader, args=(proc.stdout, stdout_chunks, True), daemon=True)
    t_stderr = threading.Thread(target=reader, args=(proc.stderr, stderr_chunks, False), daemon=True)
    t_stdout.start()
    t_stderr.start()

    deadline = time.monotonic() + timeout_s
    timed_out = False

    while True:
        ret = proc.poll()
        if ret is not None:
            break
        if time.monotonic() > deadline:
            timed_out = True
            _kill_process_tree(proc)
            break
        time.sleep(0.05)

    # Join reader threads with a short timeout
    t_stdout.join(timeout=1.0)
    t_stderr.join(timeout=1.0)

    try:
        proc.wait(timeout=1.0)
    except Exception:
        _kill_process_tree(proc)

    if timed_out:
        raise TimeoutError(f"Execution timed out after {timeout_s} seconds (process terminated by watchdog)")

    stdout_str = b"".join(stdout_chunks).decode("utf-8", errors="replace")
    stderr_str = b"".join(stderr_chunks).decode("utf-8", errors="replace")

    if stdout_truncated or len(stdout_str) > MAX_BOUNDED_OUTPUT_CHARS:
        stdout_str = stdout_str[:MAX_BOUNDED_OUTPUT_CHARS] + "\n... [STDOUT TRUNCATED BY PROVENANCE SANDBOX BOUNDARY]"
    if stderr_truncated or len(stderr_str) > MAX_BOUNDED_OUTPUT_CHARS:
        stderr_str = stderr_str[:MAX_BOUNDED_OUTPUT_CHARS] + "\n... [STDERR TRUNCATED BY PROVENANCE SANDBOX BOUNDARY]"

    return subprocess.CompletedProcess(
        args=args,
        returncode=proc.returncode if proc.returncode is not None else -1,
        stdout=stdout_str,
        stderr=stderr_str
    )
