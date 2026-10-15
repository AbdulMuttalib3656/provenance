from __future__ import annotations
import difflib
import logging
from pathlib import Path
from fastapi import FastAPI, HTTPException, status, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from ..config import get_settings, ROOT_DIR
from ..core.projects import list_projects, get_project, get_project_file
from ..core.zip_import import validate_and_extract_zip, ZipValidationError
from ..verification import get_active_methods, is_active_method
from ..verification.orchestrator import execute_verification_pipeline, VerificationRequestError
from ..storage.db import list_runs, get_run, list_experiments, get_experiment
from ..research import (
    get_corpus_summary,
    list_benchmark_tasks,
    get_benchmark_task,
    get_task_mutants,
    evaluate_against_oracle,
    OracleEvaluationError,
    run_benchmark_experiment,
)

logger = logging.getLogger("provenance.api")

app = FastAPI(
    title="PROVENANCE Verification Platform",
    description="Independent verification for AI-generated software.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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

class ExperimentRunRequest(BaseModel):
    name: str = "Reproducible Benchmark Experiment"
    task_ids: list[str] | None = None

# ==============================================================================
# Workstation & Platform Endpoints
# ==============================================================================

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "platform": "PROVENANCE", "version": "1.0.0"}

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
    try:
        content = await file.read()
        res = validate_and_extract_zip(content, project_name=project_name)
        return res
    except ZipValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"ZIP import unexpected error: {e}")
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")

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
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Verification pipeline unexpected error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during verification pipeline execution."
        )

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
        return evaluate_against_oracle(
            task_id=req.task_id,
            candidate_source=req.candidate_source,
            is_clean_control=req.is_clean_control,
            test_inputs=req.test_inputs,
        )
    except OracleEvaluationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Oracle evaluation unexpected error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during independent oracle evaluation."
        )

@app.post("/api/research/experiments/run")
def api_research_run_experiment(req: ExperimentRunRequest):
    try:
        return run_benchmark_experiment(name=req.name, task_ids=req.task_ids)
    except Exception as e:
        logger.error(f"Experiment execution error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while executing the benchmark experiment."
        )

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

