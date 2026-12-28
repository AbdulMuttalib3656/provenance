"""Authoritative verification method registry and orchestration interface.

Strictly defines the active verification methods supported by the PROVENANCE platform.
Excludes T2-Enhanced Differential Testing from active registries, APIs, and dispatchers.
The Independent Oracle serves solely as a reference/research benchmark check, not an active Workstation method.
"""
from __future__ import annotations

ACTIVE_METHODS = ["t1", "t2", "t3-g", "t3-l", "t3-i"]
METHOD_LABELS = {
    "t1": "T1 Conventional Testing",
    "t2": "T2 Property Testing",
    "t3-g": "T3-G Bounded SMT Verification",
    "t3-l": "T3-L LLM Formalization",
    "t3-i": "T3-I Loop Invariant Discovery (CEGIS-Flow)",
}

def is_active_method(method_id: str) -> bool:
    return method_id.strip().lower() in ACTIVE_METHODS

def get_active_methods() -> list[str]:
    return list(ACTIVE_METHODS)
