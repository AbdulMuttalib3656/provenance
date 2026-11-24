from __future__ import annotations

import difflib
import json
import logging
import os
import re
import urllib.error
import urllib.request
import uuid

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..config import ROOT_DIR, get_settings
from ..core.projects import (
    DEMO_PROJECTS,
    add_project_version,
    get_project,
    get_project_dir,
    get_project_file,
    list_projects,
)
from ..core.zip_import import ZipValidationError, validate_and_extract_zip
from ..logging_setup import configure_logging
from ..research import (
    OracleEvaluationError,
    get_benchmark_task,
    get_corpus_summary,
    get_task_mutants,
    list_benchmark_tasks,
    run_benchmark_experiment,
)
from ..research.oracle import evaluate_against_oracle_isolated
from ..security.sandbox import validate_safe_path
from ..storage.db import get_experiment, get_run, list_experiments, list_runs
from ..verification import get_active_methods
from ..verification.orchestrator import VerificationRequestError, execute_verification_pipeline
from .middleware import BasicAuthMiddleware, RequestContextMiddleware

configure_logging()
logger = logging.getLogger("provenance.api")

app = FastAPI(
    title="PROVENANCE Verification Platform",
    description="Independent verification for AI-generated software.",
    version="1.0.0",
)

app.add_middleware(RequestContextMiddleware, max_body_bytes=get_settings().max_request_bytes)
# Added last so it runs first: unauthenticated requests never reach the app.
app.add_middleware(BasicAuthMiddleware, credentials=get_settings().basic_auth)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

class VerificationRequest(BaseModel):
    project_id: str
    version: str = "1"
    methods: list[str] = Field(default_factory=lambda: ["t1"])

class OracleEvaluationRequest(BaseModel):
    task_id: str
    candidate_source: str | None = None
    is_clean_control: bool = False
    test_inputs: list[dict] | None = None

class LLMKeyConfigRequest(BaseModel):
    api_key: str
    model: str | None = None

class RepairProposeRequest(BaseModel):
    project_id: str
    version: str = "1"
    finding_id: str | None = None
    file_path: str | None = None

class RepairApplyRequest(BaseModel):
    project_id: str
    base_version: str = "1"
    file_path: str
    new_content: str
    patch_type: str = "ai"

class ExperimentRunRequest(BaseModel):
    name: str = "Reproducible Benchmark Experiment"
    task_ids: list[str] | None = None

# ==============================================================================
# Workstation & Platform Endpoints
# ==============================================================================

@app.get("/api/health")
def health_check():
    """Liveness and readiness in one call: 200 only when the database and solvers are usable."""
    from fastapi.responses import JSONResponse

    from ..storage.db import init_db

    checks: dict[str, str] = {}
    try:
        init_db()
        checks["database"] = "ok"
    except Exception as e:  # noqa: BLE001 - report, do not crash the probe
        checks["database"] = f"error: {type(e).__name__}"
    try:
        import z3
        checks["z3"] = f"ok ({z3.get_version_string()})"
    except Exception as e:  # noqa: BLE001
        checks["z3"] = f"error: {type(e).__name__}"
    try:
        import hypothesis
        checks["hypothesis"] = f"ok ({hypothesis.__version__})"
    except Exception as e:  # noqa: BLE001
        checks["hypothesis"] = f"error: {type(e).__name__}"
    checks["frontend"] = "ok" if (ROOT_DIR / "frontend" / "index.html").is_file() else "missing"

    healthy = all(v.startswith("ok") for k, v in checks.items() if k != "frontend")
    body = {"status": "healthy" if healthy else "unhealthy", "platform": "PROVENANCE",
            "version": app.version, "checks": checks}
    return JSONResponse(body, status_code=200 if healthy else 503)

@app.get("/api/config")
def get_api_config():
    s = get_settings()
    return {
        "env": s.env,
        "active_methods": get_active_methods(),
        "llm_provider_configured": s.groq_api_key is not None,
        "offline_capable": True,
    }

@app.get("/api/product/projects")
def api_list_projects():
    return list_projects()

@app.get("/api/product/projects/{project_id}")
def api_get_project(project_id: str):
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    return p

@app.post("/api/product/projects/import-zip")
async def api_import_project_zip(
    file: UploadFile = File(...),
    project_name: str | None = Form(None)
):
    from ..core import zip_import

    # Read in chunks and stop as soon as the archive limit is passed, instead of
    # loading an arbitrarily large upload into memory first.
    limit = zip_import.MAX_ARCHIVE_BYTES
    chunks: list[bytes] = []
    total = 0
    while chunk := await file.read(1024 * 1024):
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                status_code=413,
                detail=f"Archive exceeds the maximum allowed size of {limit} bytes.",
            )
        chunks.append(chunk)
    content = b"".join(chunks)

    try:
        res = validate_and_extract_zip(content, project_name=project_name)
        return res
    except ZipValidationError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.error(f"ZIP import unexpected error: {e}")
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}") from e

@app.get("/api/product/projects/{project_id}/file")
def api_get_project_file_query(project_id: str, path: str):
    f = get_project_file(project_id, path)
    if not f:
        raise HTTPException(status_code=404, detail=f"File '{path}' not found in project '{project_id}'")
    return f

@app.get("/api/product/projects/{project_id}/files/{file_path:path}")
def api_get_project_file(project_id: str, file_path: str):
    f = get_project_file(project_id, file_path)
    if not f:
        raise HTTPException(status_code=404, detail=f"File '{file_path}' not found in project '{project_id}'")
    return f

@app.get("/api/product/projects/{project_id}/history")
def api_get_project_history(project_id: str):
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    return list_runs(project_id)

@app.get("/api/product/projects/{project_id}/repair")
def api_get_project_repair(project_id: str):
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    if "2" not in p.get("versions", []):
        raise HTTPException(status_code=404, detail=f"No repaired candidate version available for '{project_id}'")

    v1_file = get_project_file(project_id, p["default_file"])
    v2_name = p["default_file"].replace(".py", "_v2.py")
    v2_file = get_project_file(project_id, v2_name)
    if not v1_file or not v2_file:
        raise HTTPException(status_code=404, detail="Candidate source files not found for repair comparison")

    v1_lines = v1_file["content"].splitlines(keepends=True)
    v2_lines = v2_file["content"].splitlines(keepends=True)
    diff = "".join(difflib.unified_diff(
        v1_lines, v2_lines,
        fromfile=f"a/{p['default_file']} (Candidate v1)",
        tofile=f"b/{v2_name} (Candidate v2 - Repaired)"
    ))

    return {
        "project_id": project_id,
        "original_version": "1",
        "proposed_version": "2",
        "original_file": p["default_file"],
        "repaired_file": v2_name,
        "diff": diff,
        "verification_status": "unverified",
        "description": "Proposed patch resolving state machine invariant violations. Note: Not verified until verification suite is executed."
    }


# ==============================================================================
# LLM Provider Configuration & Connection Endpoints
# ==============================================================================

# ==============================================================================
# Verification Readiness & Preparation Endpoints
# ==============================================================================

class PrepareRequest(BaseModel):
    method: str
    options: dict = Field(default_factory=dict)

class ApproveArtifactRequest(BaseModel):
    method: str
    approved_code: str | None = None

@app.get("/api/product/projects/{project_id}/analysis")
def api_get_project_analysis(project_id: str):
    from ..core.analyzer import analyze_project
    try:
        return analyze_project(project_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Project analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}") from e

@app.get("/api/product/projects/{project_id}/readiness")
def api_get_project_readiness(project_id: str, candidate_version: str = "1"):
    from ..core.readiness import assess_readiness
    try:
        return assess_readiness(project_id, candidate_version=candidate_version)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Readiness assessment failed: {e}")
        raise HTTPException(status_code=500, detail=f"Readiness assessment failed: {str(e)}") from e

@app.post("/api/product/projects/{project_id}/prepare")
def api_prepare_project_artifact(project_id: str, req: PrepareRequest):
    from ..core.preparation import PreparationError, prepare_artifact
    try:
        return prepare_artifact(project_id, req.method, req.options)
    except PreparationError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Artifact preparation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Artifact preparation failed: {str(e)}") from e

@app.post("/api/product/projects/{project_id}/approve-artifact")
def api_approve_project_artifact(project_id: str, req: ApproveArtifactRequest):
    from ..core.preparation import PreparationError, approve_artifact
    try:
        return approve_artifact(project_id, req.method, req.approved_code)
    except PreparationError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Artifact approval failed: {e}")
        raise HTTPException(status_code=500, detail=f"Artifact approval failed: {str(e)}") from e


def _require_runtime_key_config() -> None:
    if not get_settings().allow_runtime_key_config:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Runtime LLM key configuration is disabled. Set GROQ_API_KEY in the server environment.",
        )


@app.post("/api/config/llm-provider")
def api_set_llm_provider(req: LLMKeyConfigRequest):
    _require_runtime_key_config()
    key = req.api_key.strip()
    if not key:
        raise HTTPException(status_code=400, detail="API key cannot be empty")
    
    os.environ["GROQ_API_KEY"] = key
    s = get_settings()
    s.groq_api_key = key
    if req.model:
        s.llm_model = req.model.strip()
        
    return {
        "success": True,
        "message": "LLM Provider key securely stored in server environment.",
        "provider_configured": True,
        "model": s.llm_model
    }

@app.post("/api/config/llm-provider/test")
def api_test_llm_provider():
    _require_runtime_key_config()
    s = get_settings()
    key = s.groq_api_key or os.getenv("GROQ_API_KEY")
    if not key:
        return {
            "success": False,
            "error": "No LLM provider key configured. Please enter a Groq API key."
        }
    
    # Test connection via Groq models API
    test_url = "https://api.groq.com/openai/v1/models"
    test_req = urllib.request.Request(
        test_url,
        headers={
            "Authorization": f"Bearer {key}",
            "User-Agent": "PROVENANCE-Verification-Platform/1.0"
        }
    )
    try:
        with urllib.request.urlopen(test_req, timeout=10.0) as resp:
            if resp.status == 200:
                return {
                    "success": True,
                    "message": "Successfully connected to Groq Cloud API.",
                    "model": s.llm_model
                }
            else:
                return {
                    "success": False,
                    "error": f"Provider returned HTTP {resp.status}"
                }
    except urllib.error.HTTPError as e:
        return {
            "success": False,
            "error": f"Authentication failed: HTTP {e.code} ({e.reason})"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Network or connection error: {str(e)}"
        }

# ==============================================================================
# AI Code Correction & Candidate Patch Management
# ==============================================================================

@app.post("/api/repair/propose")
def api_repair_propose(req: RepairProposeRequest):
    s = get_settings()
    key = s.groq_api_key or os.getenv("GROQ_API_KEY")
    
    p = get_project(req.project_id)
    if not p:
        raise HTTPException(status_code=404, detail=f"Project '{req.project_id}' not found")
        
    file_path = req.file_path or p["default_file"]
    file_data = get_project_file(req.project_id, file_path)
    if not file_data:
        raise HTTPException(status_code=404, detail=f"Source file '{file_path}' not found in project")
        
    if not key:
        return {
            "provider_configured": False,
            "message": (
                "AI-assisted code correction requires a configured LLM provider. "
                "Set your Groq API key in Settings, or use Manual Code Edit to inspect and patch the candidate code directly. "
                "No automated patch has been generated."
            ),
            "can_manual_edit": True,
            "original_file": file_path,
            "original_content": file_data["content"]
        }
        
    # Provider is configured: make real provider call to generate patch
    prompt = f"""You are an automated software repair engine for an independent verification platform.
Target Project: {req.project_id}
Finding ID: {req.finding_id or 'invariant_violation'}
File: {file_path}

Candidate Code:
```python
{file_data['content']}
```

Analyze the failure and produce a targeted patch to fix the defect while preserving semantics.
Output ONLY a JSON object in this format:
{{
  "explanation": "concise explanation of the fix",
  "patched_code": "complete patched source code"
}}
"""
    groq_url = "https://api.groq.com/openai/v1/chat/completions"
    payload = json.dumps({
        "model": s.llm_model,
        "messages": [
            {"role": "system", "content": "You are a code repair assistant that outputs valid JSON only."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"}
    }).encode("utf-8")
    
    req_obj = urllib.request.Request(
        groq_url,
        data=payload,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "PROVENANCE-Verification-Platform/1.0"
        }
    )
    
    try:
        with urllib.request.urlopen(req_obj, timeout=25.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            explanation = parsed.get("explanation", "Targeted invariant guard added.")
            patched_code = parsed.get("patched_code", file_data["content"])
            
            # Compute unified diff
            orig_lines = file_data["content"].splitlines(keepends=True)
            patched_lines = patched_code.splitlines(keepends=True)
            diff = "".join(difflib.unified_diff(
                orig_lines, patched_lines,
                fromfile=f"a/{file_path} (Candidate v{req.version})",
                tofile=f"b/{file_path} (AI-Proposed Patch)"
            ))
            
            return {
                "provider_configured": True,
                "proposal_id": f"prop-{uuid.uuid4().hex[:8]}",
                "explanation": explanation,
                "diff": diff,
                "patched_content": patched_code,
                "status": "proposed_unverified",
                "label": "AI-Proposed Patch — Not Yet Verified",
                "disclaimer": "AI-generated patches are proposals and must be independently verified by the verification suite before acceptance."
            }
    except Exception as e:
        logger.error(f"Groq API repair call failed: {e}")
        return {
            "provider_configured": True,
            "error": f"Provider request failed: {str(e)}",
            "message": "AI patch generation failed due to provider error. You may edit code manually.",
            "can_manual_edit": True,
            "original_file": file_path,
            "original_content": file_data["content"]
        }

@app.post("/api/repair/apply")
def api_repair_apply(req: RepairApplyRequest):
    p = get_project(req.project_id)
    if not p:
        raise HTTPException(status_code=404, detail=f"Project '{req.project_id}' not found")
        
    p_dir = get_project_dir(req.project_id)
    if not p_dir:
        raise HTTPException(status_code=404, detail="Project directory not found")
        
    # Determine new version
    current_versions = [int(v) for v in p.get("versions", ["1"]) if v.isdigit()]
    next_ver = str(max(current_versions) + 1) if current_versions else "2"
    
    # Target filename for new candidate version
    base_file = req.file_path
    if req.project_id in DEMO_PROJECTS:
        new_file_name = base_file.replace(".py", f"_v{next_ver}.py")
    else:
        # Custom project: write to candidate versioned path or isolated file
        if base_file.endswith(".py"):
            new_file_name = re.sub(r'(_v\d+)?\.py$', f'_v{next_ver}.py', base_file)
        else:
            new_file_name = f"{base_file}.v{next_ver}"
            
    dest_path = validate_safe_path(new_file_name, p_dir)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Save the new candidate version, preserving base version file untouched!
    dest_path.write_text(req.new_content, encoding="utf-8")
    
    # Register new version
    add_project_version(req.project_id, next_ver)
    
    return {
        "success": True,
        "project_id": req.project_id,
        "base_version": req.base_version,
        "new_version": next_ver,
        "file_path": new_file_name,
        "patch_type": req.patch_type,
        "message": f"Candidate Version {next_ver} created successfully. Click 'Run Verification' to verify."
    }

@app.get("/api/product/projects/{project_id}/reference-diff")
def api_get_reference_diff(project_id: str):
    p = get_project(project_id)
    if not p:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    if "2" not in p.get("versions", []):
        raise HTTPException(status_code=404, detail=f"No reference candidate V2 found for '{project_id}'")
        
    v1_file = get_project_file(project_id, p["default_file"])
    v2_name = p["default_file"].replace(".py", "_v2.py")
    v2_file = get_project_file(project_id, v2_name)
    if not v1_file or not v2_file:
        raise HTTPException(status_code=404, detail="Candidate source files not found")
        
    v1_lines = v1_file["content"].splitlines(keepends=True)
    v2_lines = v2_file["content"].splitlines(keepends=True)
    diff = "".join(difflib.unified_diff(
        v1_lines, v2_lines,
        fromfile=f"a/{p['default_file']} (Candidate V1 - Faulty)",
        tofile=f"b/{v2_name} (Reference Candidate V2 - Baseline Control)"
    ))
    
    return {
        "project_id": project_id,
        "original_version": "1",
        "reference_version": "2",
        "diff": diff,
        "is_ai_generated": False,
        "label": "Pre-authored Benchmark Control (Candidate V2)",
        "description": "Pre-authored reference control candidate provided for baseline comparison. Not generated by AI in this session."
    }

@app.post("/api/verify")
def api_verify(request: VerificationRequest):
    try:
        result = execute_verification_pipeline(
            project_id=request.project_id,
            version=request.version,
            methods=request.methods,
            timeout_s=get_settings().max_execution_timeout_s
        )
        return result
    except VerificationRequestError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Verification pipeline unexpected error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during verification pipeline execution."
        ) from e

@app.get("/api/runs")
def api_list_runs(project_id: str | None = None):
    return list_runs(project_id)

@app.get("/api/runs/{run_id}")
def api_get_run(run_id: str):
    r = get_run(run_id)
    if not r:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return r

# ==============================================================================
# Research Lab & Benchmark Corpus Endpoints
# ==============================================================================

@app.get("/api/research/method-benchmark")
def api_research_method_benchmark():
    """Recorded results of benchmarks/run.py: unit tests vs properties vs LLM-only judge."""
    from ..research.method_benchmark import load_summary

    return load_summary()


@app.get("/api/research/stats")
def api_research_stats():
    return get_corpus_summary()

@app.get("/api/research/tasks")
def api_research_list_tasks():
    return list_benchmark_tasks()

@app.get("/api/research/tasks/{task_id}")
def api_research_get_task(task_id: str):
    t = get_benchmark_task(task_id)
    if not t:
        raise HTTPException(status_code=404, detail=f"Benchmark task '{task_id}' not found")
    return t

@app.get("/api/research/tasks/{task_id}/mutants")
def api_research_get_task_mutants(task_id: str):
    return get_task_mutants(task_id)

@app.post("/api/research/evaluate")
def api_research_evaluate_oracle(req: OracleEvaluationRequest):
    try:
        return evaluate_against_oracle_isolated(
            task_id=req.task_id,
            candidate_source=req.candidate_source,
            is_clean_control=req.is_clean_control,
            test_inputs=req.test_inputs,
        )
    except OracleEvaluationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Oracle evaluation unexpected error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during independent oracle evaluation."
        ) from e

@app.post("/api/research/experiments/run")
def api_research_run_experiment(req: ExperimentRunRequest):
    try:
        return run_benchmark_experiment(name=req.name, task_ids=req.task_ids)
    except Exception as e:
        logger.error(f"Experiment execution error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while executing the benchmark experiment."
        ) from e

@app.get("/api/research/experiments")
def api_research_list_experiments():
    return list_experiments()

@app.get("/api/research/experiments/{experiment_id}")
def api_research_get_experiment(experiment_id: str):
    exp = get_experiment(experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found")
    return exp

# ==============================================================================
# Static Frontend Serving
# ==============================================================================

frontend_dir = ROOT_DIR / "frontend"
if frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")

