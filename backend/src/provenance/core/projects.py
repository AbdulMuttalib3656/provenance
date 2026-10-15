from __future__ import annotations
from pathlib import Path
from ..config import ROOT_DIR
from .contracts import load_contract, Contract
from ..security.sandbox import validate_safe_path

DEMO_PROJECTS = {
    "order-service": {
        "name": "Order & Payment Service",
        "description": "Multi-step payment, cancellation, and shipping state machine.",
        "tags": ["state-machine", "payments", "workflow"],
        "default_file": "src/order_service.py",
        "versions": ["1", "2"]
    },
    "access-control": {
        "name": "Access Control Service",
        "description": "Role-based authorization system with role inheritance.",
        "tags": ["security", "rbac"],
        "default_file": "src/access_control.py",
        "versions": ["1", "2"]
    },
    "clean-reference": {
        "name": "Clean Reference Service",
        "description": "Formally verified session management reference implementation.",
        "tags": ["reference", "sessions"],
        "default_file": "src/session_service.py",
        "versions": ["1"]
    }
}

def get_projects_dir() -> Path:
    return ROOT_DIR / "projects"

def get_project(project_id: str) -> dict | None:
    if project_id not in DEMO_PROJECTS:
        return None
    meta = DEMO_PROJECTS[project_id]
    p_dir = get_projects_dir() / project_id
    if not p_dir.is_dir():
        return None
    contract = load_contract(p_dir / "provenance.yaml")

    files = []
    for f in p_dir.rglob("*"):
        if f.is_file() and not any(part.startswith((".", "__pycache__")) for part in f.parts):
            files.append(str(f.relative_to(p_dir)).replace("\\", "/"))
    files.sort()

    return {
        "project_id": project_id,
        "name": meta["name"],
        "description": meta["description"],
        "tags": meta["tags"],
        "default_file": meta["default_file"],
        "versions": meta["versions"],
        "contract": contract.model_dump() if contract else None,
        "files": files,
    }

def list_projects() -> list[dict]:
    return [get_project(pid) for pid in DEMO_PROJECTS if get_project(pid) is not None]

def get_project_file(project_id: str, file_path: str) -> dict | None:
    p_dir = get_projects_dir() / project_id
    if not p_dir.is_dir():
        return None
    try:
        safe_f = validate_safe_path(file_path, p_dir)
        if not safe_f.is_file():
            return None
        return {
            "path": file_path,
            "content": safe_f.read_text(encoding='utf-8', errors='replace'),
            "size": safe_f.stat().st_size,
        }
    except Exception:
        return None
