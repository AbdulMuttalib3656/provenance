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
