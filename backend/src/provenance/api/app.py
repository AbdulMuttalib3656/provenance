from __future__ import annotations
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from ..config import get_settings, ROOT_DIR
from ..core.projects import list_projects, get_project, get_project_file
from ..verification import get_active_methods, is_active_method
from ..storage.db import list_runs, get_run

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

@app.get("/api/product/projects/{project_id}/files/{file_path:path}")
def api_get_project_file(project_id: str, file_path: str):
    f = get_project_file(project_id, file_path)
    if not f:
        raise HTTPException(status_code=404, detail=f"File '{file_path}' not found in project '{project_id}'")
    return f

@app.get("/api/runs")
def api_list_runs(project_id: str | None = None):
    return list_runs(project_id)

@app.get("/api/runs/{run_id}")
def api_get_run(run_id: str):
    r = get_run(run_id)
    if not r:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return r
