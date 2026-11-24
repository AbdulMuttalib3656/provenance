from __future__ import annotations

import json
import os
import re
from pathlib import Path

from ..config import ROOT_DIR, get_settings
from ..security.sandbox import validate_safe_path
from .contracts import load_contract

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
        "description": "Session management service with a passing test suite, used as a clean control.",
        "tags": ["reference", "sessions"],
        "default_file": "src/session_service.py",
        "versions": ["1"],
        "type": "demo",
        "verification_supported": True,
    }
}

def get_projects_dir() -> Path:
    return ROOT_DIR / "projects"


def get_imported_dir() -> Path:
    """Where uploaded projects are stored (PROVENANCE_IMPORTED_DIR, default projects/imported)."""
    override = os.getenv("PROVENANCE_IMPORTED_DIR")
    return Path(override) if override else get_projects_dir() / "imported"

_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")


def is_valid_project_id(project_id: str) -> bool:
    """Project ids are single path segments: letters, digits, '-' and '_' only."""
    return isinstance(project_id, str) and bool(_PROJECT_ID_RE.match(project_id))


def get_project_dir(project_id: str) -> Path | None:
    if not is_valid_project_id(project_id):
        return None
    if project_id in DEMO_PROJECTS:
        p = get_projects_dir() / project_id
        if p.is_dir():
            return p

    # Check imported projects
    imported_dir = get_imported_dir() / project_id
    if imported_dir.is_dir():
        return imported_dir

    return None

def candidate_module_name(project_id: str, version: str) -> str:
    """Module stem holding a demo candidate: V1 is the base file, VN is '<stem>_vN'."""
    stem = Path(DEMO_PROJECTS[project_id]["default_file"]).stem
    v = str(version).lower().lstrip("v")
    return stem if v in ("", "1") else f"{stem}_v{v}"


def _demo_versions(project_id: str, p_dir: Path) -> list[str]:
    """Built-in versions plus repaired versions whose candidate file exists."""
    versions = list(DEMO_PROJECTS[project_id]["versions"])
    meta_path = p_dir / ".provenance_meta.json"
    if meta_path.is_file():
        try:
            extra = json.loads(meta_path.read_text(encoding="utf-8")).get("versions", [])
        except (OSError, ValueError):
            extra = []
        src_dir = (p_dir / DEMO_PROJECTS[project_id]["default_file"]).parent
        for v in extra:
            v = str(v)
            if v not in versions and (src_dir / f"{candidate_module_name(project_id, v)}.py").is_file():
                versions.append(v)
    return versions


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

    # Discover test files and source files
    discovered_tests = [
        f for f in files
        if (f.startswith("tests/") or Path(f).name.startswith("test_") or "/tests/" in f)
        and f.endswith(".py")
    ]
    discovered_sources = [
        f for f in files
        if f.endswith(".py") and f not in discovered_tests
    ]

    has_provider = bool(get_settings().groq_api_key or os.getenv("GROQ_API_KEY"))

    if project_id in DEMO_PROJECTS:
        meta = DEMO_PROJECTS[project_id]
        name = meta["name"]
        description = meta["description"]
        tags = meta["tags"]
        default_file = meta["default_file"]
        versions = _demo_versions(project_id, p_dir)
        proj_type = "demo"
        verif_supported = meta.get("verification_supported", True)

        supported_methods = {
            "t1": {"supported": True, "reason": "Deterministic test suite configured"},
            "t2": {"supported": project_id == "order-service", "reason": "Hypothesis property harness configured" if project_id == "order-service" else "Requires Hypothesis property harness"},
            "t3-g": {"supported": project_id == "order-service", "reason": "SMT transition model configured" if project_id == "order-service" else "Requires discrete state machine model"},
            "t3-l": {"supported": has_provider, "reason": "Provider configured in settings" if has_provider else "Requires LLM provider configured in Settings"}
        }
    else:
        # User-imported project
        name = project_id.replace("custom-", "").replace("-", " ").title()
        description = f"User-imported project containing {len(files)} files."
        tags = ["imported", "custom"]
        default_file = discovered_sources[0] if discovered_sources else (discovered_tests[0] if discovered_tests else (files[0] if files else "provenance.yaml"))

        # Version tracking for custom project
        versions = ["1"]
        meta_json_path = p_dir / ".provenance_meta.json"
        if meta_json_path.is_file():
            try:
                m_data = json.loads(meta_json_path.read_text(encoding="utf-8"))
                versions = list(m_data.get("versions", ["1"]))
                name = m_data.get("name", name)
                description = m_data.get("description", description)
            except Exception:
                pass
        else:
            # Check for candidate versions in filenames
            for f in files:
                if "_v2" in f and "2" not in versions:
                    versions.append("2")
                elif "_v3" in f and "3" not in versions:
                    versions.append("3")

        proj_type = "imported"
        # Custom project verification is supported if deterministic tests are present!
        has_contract = contract is not None and len(contract.invariants) > 0
        verif_supported = len(discovered_tests) > 0 or has_contract

        has_t2_harness = (p_dir / "verification" / "hypothesis_harness.py").is_file() or any(f.endswith(".py") and "hypothesis" in f.lower() for f in files)
        has_t3g_model = (p_dir / "verification" / "smt_model.py").is_file() or any(f.endswith(".py") and "smt" in f.lower() for f in files)

        supported_methods = {
            "t1": {
                "supported": len(discovered_tests) > 0,
                "reason": f"Discovered {len(discovered_tests)} test file(s)" if discovered_tests else "No test_*.py files discovered"
            },
            "t2": {
                "supported": has_t2_harness,
                "reason": "Hypothesis harness present" if has_t2_harness else "Requires Hypothesis property harness (verification/hypothesis_harness.py)"
            },
            "t3-g": {
                "supported": has_t3g_model,
                "reason": "SMT model present" if has_t3g_model else "Requires discrete state machine model (verification/smt_model.py)"
            },
            "t3-l": {
                "supported": has_provider,
                "reason": "Provider configured in settings" if has_provider else "Requires LLM provider configured in Settings"
            }
        }

    return {
        "project_id": project_id,
        "name": name,
        "description": description,
        "tags": tags,
        "default_file": default_file,
        "versions": versions,
        "type": proj_type,
        "verification_supported": verif_supported,
        "supported_methods": supported_methods,
        "contract": contract.model_dump() if contract else None,
        "files": files,
        "tests": discovered_tests,
        "sources": discovered_sources,
    }

def add_project_version(project_id: str, new_version: str) -> None:
    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        return
    meta_json_path = p_dir / ".provenance_meta.json"
    m_data = {}
    if meta_json_path.is_file():
        try:
            m_data = json.loads(meta_json_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    versions = list(m_data.get("versions", ["1"]))
    if str(new_version) not in versions:
        versions.append(str(new_version))
    m_data["versions"] = versions
    meta_json_path.write_text(json.dumps(m_data, indent=2), encoding="utf-8")

def list_projects() -> list[dict]:
    res = [get_project(pid) for pid in DEMO_PROJECTS if get_project(pid) is not None]

    # List any imported projects
    imported_base = get_imported_dir()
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
