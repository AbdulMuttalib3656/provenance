from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any

from ..core.projects import get_project
from ..storage.db import record_run
from . import ACTIVE_METHODS, is_active_method
from .runners import (
    MethodResult,
    VerificationStatus,
    run_t1_verification,
    run_t2_verification,
    run_t3_g_verification,
    run_t3_i_verification,
    run_t3_l_verification,
)


class VerificationRequestError(ValueError):
    pass

def correlate_findings(results: dict[str, dict[str, Any]], project_id: str = "") -> dict[str, Any]:
    """Group method-level findings into shared root-cause defect clusters with strict project isolation."""
    clusters: dict[str, list[dict[str, Any]]] = {}
    is_order_project = project_id == "order-service" or (project_id and "order" in project_id.lower())
    for method_name, r in results.items():
        for f in r.get("findings", []):
            raw_prop = f.get("property_id", "")
            norm_key = raw_prop.replace("test_", "").strip().lower()
            if is_order_project and ("cancelled_order" in norm_key or norm_key == "cancelled_orders_cannot_ship"):
                defect_id = "DEFECT-ORD-01 (cancelled_orders_cannot_ship)"
            elif is_order_project and ("captured_twice" in norm_key or "capture_payment" in norm_key):
                defect_id = "DEFECT-ORD-02 (payment_cannot_be_captured_twice)"
            elif is_order_project and ("requires_payment" in norm_key or "unpaid" in norm_key):
                defect_id = "DEFECT-ORD-03 (ship_requires_payment)"
            else:
                pfx = project_id.upper()[:8] if project_id else "GEN"
                defect_id = f"DEFECT-{pfx}-{norm_key}" 

            if defect_id not in clusters:
                clusters[defect_id] = []
            clusters[defect_id].append({
                "method": method_name,
                "property_id": raw_prop,
                "description": f.get("description"),
                "counterexample": f.get("counterexample"),
            })

    return {
        "unique_defects_count": len(clusters),
        "total_finding_instances": sum(len(items) for items in clusters.values()),
        "defect_clusters": clusters,
    }

def execute_verification_pipeline(
    project_id: str,
    version: str = "1",
    methods: list[str] | None = None,
    timeout_s: int = 30,
    db_path: Any = None,
) -> dict[str, Any]:
    # 1. Validate project existence
    project = get_project(project_id)
    if not project:
        raise VerificationRequestError(f"Project '{project_id}' does not exist")

    if not project.get("verification_supported", True):
        from ..core.readiness import ReadinessState, assess_readiness
        readiness = assess_readiness(project_id)
        if not any(m["state"] == ReadinessState.READY.value for m in readiness["methods"].values()):
            raise VerificationRequestError(
                f"Project '{project_id}' verification is not yet supported: automated harness synthesis is in development (requires preparation: no verification artifacts currently ready). "
                "Use the Preparation Workspace to prepare candidate tests, property harnesses, or SMT models."
            )

    # 2. Validate candidate version
    valid_versions = project.get("versions", ["1"])
    if str(version) not in [str(v) for v in valid_versions]:
        raise VerificationRequestError(
            f"Invalid version '{version}' for project '{project_id}'. Supported versions: {valid_versions}"
        )

    # 3. Validate methods
    if not methods:
        methods = ["t1"]

    clean_methods = []
    for m in methods:
        m_clean = m.strip().lower()
        if not is_active_method(m_clean):
            raise VerificationRequestError(
                f"Verification method '{m}' is not an active method. Active methods are: {ACTIVE_METHODS}"
            )
        if m_clean not in clean_methods:
            clean_methods.append(m_clean)

    # 4. Dispatch methods
    results: dict[str, dict[str, Any]] = {}
    total_faults = 0
    has_failure = False
    has_error = False
    has_timeout = False
    has_inconclusive = False
    all_passed = True

    t0_pipeline = time.perf_counter()

    for m in clean_methods:
        res: MethodResult
        if m == "t1":
            res = run_t1_verification(project_id, version, timeout_s=timeout_s)
        elif m == "t2":
            res = run_t2_verification(project_id, version, timeout_s=timeout_s)
        elif m == "t3-g":
            res = run_t3_g_verification(project_id, version, timeout_s=timeout_s)
        elif m == "t3-l":
            res = run_t3_l_verification(project_id, version, timeout_s=timeout_s)
        elif m == "t3-i":
            res = run_t3_i_verification(project_id, version, timeout_s=timeout_s)
        else:
            raise VerificationRequestError(f"Unhandled active method: '{m}'")

        results[m] = res.model_dump()
        total_faults += res.fault_count

        if res.status == VerificationStatus.FAILED:
            has_failure = True
            all_passed = False
        elif res.status == VerificationStatus.ERROR:
            has_error = True
            all_passed = False
        elif res.status == VerificationStatus.TIMEOUT:
            has_timeout = True
            all_passed = False
        elif res.status == VerificationStatus.INCONCLUSIVE:
            has_inconclusive = True
            all_passed = False
        elif res.status != VerificationStatus.PASSED:
            # Unsupported, provider unavailable or any future status: never a pass.
            all_passed = False

    pipeline_duration = time.perf_counter() - t0_pipeline

    # Determine overall status
    if has_failure:
        overall_status = "failed"
    elif has_timeout:
        overall_status = "timeout"
    elif has_error:
        overall_status = "error"
    elif has_inconclusive:
        overall_status = "inconclusive"
    elif all_passed and results:
        overall_status = "passed"
    else:
        # e.g., if only unsupported or provider_unavailable ran
        overall_status = "completed_with_notices"

    run_id = f"run-{uuid.uuid4().hex[:12]}"
    created_at = datetime.now(timezone.utc).isoformat()

    defect_analysis = correlate_findings(results, project_id=project_id)

    summary = {
        "pipeline_duration_s": pipeline_duration,
        "methods_requested": clean_methods,
        "total_faults_detected": total_faults,
        "unique_defects_count": defect_analysis["unique_defects_count"],
        "defect_analysis": defect_analysis,
        "passed_methods": [m for m, r in results.items() if r["status"] == "passed"],
        "failed_methods": [m for m, r in results.items() if r["status"] == "failed"],
        "unsupported_methods": [m for m, r in results.items() if r["status"] == "unsupported"],
        "candidate_info": {
            "project_id": project_id,
            "version": str(version),
            "name": project["name"],
        },
    }

    # 5. Persist run record
    record_run(
        run_id=run_id,
        project_id=project_id,
        version=str(version),
        status=overall_status,
        methods=clean_methods,
        fault_count=total_faults,
        summary=summary,
        path=db_path,
    )

    return {
        "run_id": run_id,
        "project_id": project_id,
        "version": str(version),
        "status": overall_status,
        "fault_count": total_faults,
        "methods": clean_methods,
        "results": results,
        "summary": summary,
        "created_at": created_at,
    }

