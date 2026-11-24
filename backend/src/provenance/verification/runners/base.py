from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class VerificationStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    TIMEOUT = "timeout"
    UNSUPPORTED = "unsupported"
    INCONCLUSIVE = "inconclusive"
    PROVIDER_UNAVAILABLE = "provider_unavailable"

def new_result_marker() -> str:
    """Per-run secret prefix for the worker's result line.

    The worker learns it from a file that it deletes before loading any project
    code, so candidate output cannot reproduce it by printing a fixed string.
    This blocks accidental or naive forgery, not deliberate in-process tampering.
    """
    import secrets

    return f"PROVENANCE_RESULT_{secrets.token_hex(16)}:"


# Worker prologue: read and delete the marker file passed as the last argv entry.
WORKER_MARKER_PROLOGUE = """
import os as _os, sys as _sys
_marker_path = _sys.argv.pop()
with open(_marker_path, encoding="utf-8") as _fh:
    _RESULT_MARKER = _fh.read()
_os.remove(_marker_path)
del _marker_path, _fh
"""


def extract_marked_result(stdout: str, marker: str) -> str | None:
    """Return the JSON text from the last line carrying the per-run marker."""
    lines = [ln for ln in stdout.splitlines() if ln.startswith(marker)]
    return lines[-1][len(marker):] if lines else None


class MethodFinding(BaseModel):
    property_id: str
    description: str
    counterexample: Any = None
    severity: str = "violation"

class MethodResult(BaseModel):
    method: str
    status: VerificationStatus
    duration_s: float = 0.0
    fault_count: int = 0
    findings: list[MethodFinding] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
