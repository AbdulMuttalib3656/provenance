"""T3-I Loop-Invariant Discovery Runner (CEGIS-Flow adapter).

Delegates single-loop Python files to ``cegis_flow.adapter.prove_python_loop``.
Candidate code is parsed, never executed. Only ``VERIFIED`` (three Z3 proofs
plus an independent re-check) maps to ``PASSED``.
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from .base import MethodFinding, MethodResult, VerificationStatus

_STATUS_MAP: dict[str, VerificationStatus] = {
    "PASSED": VerificationStatus.PASSED,
    "FAILED": VerificationStatus.FAILED,
    "INCONCLUSIVE": VerificationStatus.INCONCLUSIVE,
    "UNSUPPORTED": VerificationStatus.UNSUPPORTED,
}

_VERSION_SUFFIX_RE = re.compile(r"_v(\d+)$")


def _select_candidate_files(project_dir: Path, version: str) -> list[Path]:
    src_dir = project_dir / "src"
    if not src_dir.is_dir():
        return []
    py_files = sorted(p for p in src_dir.rglob("*.py") if p.is_file() and p.name != "__init__.py")
    ver = str(version).strip()
    if ver == "1":
        return [p for p in py_files if not _VERSION_SUFFIX_RE.search(p.stem)]
    versioned = [p for p in py_files if _VERSION_SUFFIX_RE.search(p.stem) and _VERSION_SUFFIX_RE.search(p.stem).group(1) == ver]
    return versioned if versioned else [p for p in py_files if not _VERSION_SUFFIX_RE.search(p.stem)]


def _map_adapter_result(raw: Any, label: str, duration: float, version: str) -> MethodResult:
    if not isinstance(raw, dict):
        return MethodResult(
            method="t3-i",
            status=VerificationStatus.ERROR,
            error_message=f"Unexpected non-dict payload from cegis-flow adapter for {label}.",
            duration_s=duration,
        )
    raw_status = raw.get("status")
    mapped = _STATUS_MAP.get(raw_status) if isinstance(raw_status, str) else None
    if mapped is None:
        return MethodResult(
            method="t3-i",
            status=VerificationStatus.ERROR,
            error_message=f"Unrecognized status '{raw_status}' from cegis-flow adapter for {label}.",
            duration_s=duration,
        )

    findings: list[MethodFinding] = []
    if mapped == VerificationStatus.FAILED:
        findings.append(
            MethodFinding(
                property_id=f"loop_postcondition:{label}",
                description=f"CEGIS-Flow falsified loop postcondition in {label}.",
                counterexample=raw.get("trace"),
                severity="violation",
            )
        )

    return MethodResult(
        method="t3-i",
        status=mapped,
        duration_s=duration,
        fault_count=len(findings),
        findings=findings,
        error_message=raw.get("reason") if mapped in (VerificationStatus.UNSUPPORTED, VerificationStatus.INCONCLUSIVE) else None,
        details={
            "engine": "cegis-flow",
            "source_file": label,
            "cegis_verdict": raw.get("verdict"),
            "invariant": raw.get("invariant"),
            "vars": raw.get("vars"),
            "calls": raw.get("calls"),
            "reason": raw.get("reason"),
            "candidate_version": version,
            "executed_candidate": False,
        },
    )


def run_t3_i_source(
    source: str,
    timeout_s: float = 30.0,
    method: str = "gflownet",
    label: str = "<source>",
    version: str = "1",
) -> MethodResult:
    """Check a single Python loop source string via ``cegis_flow.adapter.prove_python_loop``."""
    t0 = time.perf_counter()
    try:
        from cegis_flow.adapter import prove_python_loop
    except ImportError:
        return MethodResult(
            method="t3-i",
            status=VerificationStatus.UNSUPPORTED,
            duration_s=time.perf_counter() - t0,
            error_message="cegis-flow is not installed. Install it to enable T3-I loop-invariant discovery.",
            details={"engine": "cegis-flow", "installed": False, "verification_performed": False},
        )

    try:
        raw = prove_python_loop(source, time_s=float(timeout_s), method=method)
    except Exception as exc:  # fail closed on unexpected adapter errors
        return MethodResult(
            method="t3-i",
            status=VerificationStatus.ERROR,
            duration_s=time.perf_counter() - t0,
            error_message=f"T3-I adapter error for {label}: {type(exc).__name__}: {exc}",
        )

    return _map_adapter_result(raw, label, time.perf_counter() - t0, str(version))


def run_t3_i_verification(
    project_id: str,
    version: str = "1",
    timeout_s: int = 30,
    method: str = "gflownet",
) -> MethodResult:
    """Run CEGIS-Flow loop-invariant discovery on candidate Python files in a project."""
    t0 = time.perf_counter()
    from ...core.projects import get_project_dir

    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        return MethodResult(
            method="t3-i",
            status=VerificationStatus.ERROR,
            error_message=f"Project directory '{project_id}' does not exist",
            duration_s=0.0,
        )

    try:
        from cegis_flow.adapter import prove_python_loop  # noqa: F401
    except ImportError:
        return MethodResult(
            method="t3-i",
            status=VerificationStatus.UNSUPPORTED,
            duration_s=time.perf_counter() - t0,
            error_message="cegis-flow is not installed. Install it to enable T3-I loop-invariant discovery.",
            details={"engine": "cegis-flow", "installed": False, "verification_performed": False},
        )

    files = _select_candidate_files(p_dir, str(version))
    if not files:
        return MethodResult(
            method="t3-i",
            status=VerificationStatus.UNSUPPORTED,
            duration_s=time.perf_counter() - t0,
            error_message=f"No candidate Python files found for '{project_id}' version '{version}'.",
            details={"engine": "cegis-flow", "checked_files": 0},
        )

    per_file: list[dict[str, Any]] = []
    findings: list[MethodFinding] = []
    statuses: list[VerificationStatus] = []
    per_file_budget = max(1.0, float(timeout_s) / len(files))

    for fp in files:
        rel = fp.relative_to(p_dir).as_posix()
        try:
            source = fp.read_text(encoding="utf-8")
        except Exception as exc:
            res = MethodResult(
                method="t3-i",
                status=VerificationStatus.ERROR,
                error_message=f"Could not read {rel}: {exc}",
            )
        else:
            res = run_t3_i_source(source, timeout_s=per_file_budget, method=method, label=rel, version=str(version))
        statuses.append(res.status)
        findings.extend(res.findings)
        per_file.append({
            "file": rel,
            "status": res.status.value,
            "invariant": res.details.get("invariant"),
            "reason": res.error_message or res.details.get("reason"),
            "calls": res.details.get("calls"),
        })

    if VerificationStatus.FAILED in statuses:
        overall = VerificationStatus.FAILED
    elif VerificationStatus.ERROR in statuses:
        overall = VerificationStatus.ERROR
    elif VerificationStatus.INCONCLUSIVE in statuses:
        overall = VerificationStatus.INCONCLUSIVE
    elif all(s == VerificationStatus.PASSED for s in statuses):
        overall = VerificationStatus.PASSED
    else:
        overall = VerificationStatus.UNSUPPORTED

    return MethodResult(
        method="t3-i",
        status=overall,
        duration_s=time.perf_counter() - t0,
        fault_count=len(findings),
        findings=findings,
        details={
            "engine": "cegis-flow",
            "candidate_version": str(version),
            "checked_files": len(files),
            "files": per_file,
            "executed_candidate": False,
        },
    )
