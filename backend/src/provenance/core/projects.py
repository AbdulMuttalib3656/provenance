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
        "versions": ["1", "2"],
        "type": "demo",
        "verification_supported": True,
    },
    "access-control": {
        "name": "Access Control Service",
        "description": "Role-based authorization system with role inheritance.",
        "tags": ["security", "rbac"],
        "default_file": "src/access_control.py",
        "versions": ["1", "2"],
        "type": "demo",
        "verification_supported": True,
    },
    "clean-reference": {
        "name": "Clean Reference Service",
        "description": "Formally verified session management reference implementation.",
        "tags": ["reference", "sessions"],
        "default_file": "src/session_service.py",
        "versions": ["1"],
        "type": "demo",
        "verification_supported": True,
    }
}

def get_projects_dir() -> Path:
    return ROOT_DIR / "projects"

def get_project_dir(project_id: str) -> Path | None:
    if project_id in DEMO_PROJECTS:
        p = get_projects_dir() / project_id
        if p.is_dir():
            return p

    # Check imported projects
    imported_dir = get_projects_dir() / "imported" / project_id
    if imported_dir.is_dir():
        return imported_dir

    return None

def get_project(project_id: str) -> dict | None:
    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        return None

    contract = load_contract(p_dir / "provenance.yaml")

    files = []
    for f in p_dir.rglob("*"):
        if f.is_file() and not any(part.startswith((".", "__pycache__")) for part in f.parts):
            files.append(str(f.relative_to(p_dir)).replace("\\", "/"))
    files.sort()

    if project_id in DEMO_PROJECTS:
        meta = DEMO_PROJECTS[project_id]
        name = meta["name"]
        description = meta["description"]
        tags = meta["tags"]
        default_file = meta["default_file"]
        versions = meta["versions"]
        proj_type = "demo"
        verif_supported = meta.get("verification_supported", True)
    else:
        # Imported project
        name = project_id.replace("custom-", "").replace("-", " ").title()
        description = "User-imported project."
        tags = ["imported", "custom"]
        default_file = files[0] if files else "provenance.yaml"
        versions = ["1"]
        proj_type = "imported"
        verif_supported = False

    return {
        "project_id": project_id,
        "name": name,
        "description": description,
        "tags": tags,
        "default_file": default_file,
        "versions": versions,
        "type": proj_type,
        "verification_supported": verif_supported,
        "contract": contract.model_dump() if contract else None,
        "files": files,
    }

def list_projects() -> list[dict]:
    res = [get_project(pid) for pid in DEMO_PROJECTS if get_project(pid) is not None]

    # List any imported projects
    imported_base = get_projects_dir() / "imported"
    if imported_base.is_dir():
        for item in imported_base.iterdir():
            if item.is_dir() and item.name not in DEMO_PROJECTS:
                proj = get_project(item.name)
                if proj:
                    res.append(proj)

    return res

def get_project_file(project_id: str, file_path: str) -> dict | None:
    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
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
