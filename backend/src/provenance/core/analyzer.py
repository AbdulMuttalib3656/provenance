from __future__ import annotations
import os
import re
import ast
import json
from pathlib import Path
from typing import Any
from .projects import get_project_dir, DEMO_PROJECTS
from .contracts import load_contract

def analyze_project(project_id: str) -> dict[str, Any]:
    p_dir = get_project_dir(project_id)
    if not p_dir or not p_dir.is_dir():
        raise ValueError(f"Project directory for '{project_id}' does not exist")

    all_files = []
    for f in p_dir.rglob("*"):
        if f.is_file() and not any(part.startswith((".", "__pycache__")) for part in f.parts):
            all_files.append(f)

    rel_files = [f.relative_to(p_dir).as_posix() for f in all_files]
    rel_files.sort()

    langs: dict[str, int] = {}
    ext_map = {
        ".py": "Python",
        ".js": "JavaScript",
        ".ts": "TypeScript",
        ".go": "Go",
        ".rs": "Rust",
        ".java": "Java",
        ".c": "C",
        ".cpp": "C++",
        ".md": "Markdown",
        ".yaml": "YAML",
        ".yml": "YAML",
        ".json": "JSON",
        ".toml": "TOML",
    }
    for f in all_files:
        l = ext_map.get(f.suffix.lower(), "Other")
        langs[l] = langs.get(l, 0) + 1

    primary_lang = "Python" if langs.get("Python", 0) > 0 else (list(langs.keys())[0] if langs else "Unknown")

    manifests = []
    manifest_patterns = ["pyproject.toml", "requirements.txt", "setup.py", "package.json", "Cargo.toml", "go.mod"]
    for f in rel_files:
        base = Path(f).name
        if base in manifest_patterns:
            manifests.append(f)

    test_files = [f for f in rel_files if (f.startswith("tests/") or Path(f).name.startswith("test_") or "/tests/" in f) and f.endswith(".py")]
    has_t2_harness = any("hypothesis" in f.lower() for f in rel_files)
    has_t3g_model = any("smt" in f.lower() for f in rel_files)

    contract_path = p_dir / "provenance.yaml"
    contract = load_contract(contract_path) if contract_path.is_file() else None

    invariants = []
    if contract:
        for inv in contract.invariants:
            invariants.append({
                "id": inv.id,
                "description": inv.description,
                "expected": inv.expected
            })

    ambiguities = []
    for f in rel_files:
        if f.endswith((".md", ".txt", ".yaml")):
            file_p = p_dir / Path(f)
            try:
                ctxt = file_p.read_text(encoding="utf-8", errors="ignore")
                if any(kw in ctxt.lower() for kw in ["ambiguous", "tbd", "open question", "conflicting"]):
                    ambiguities.append({
                        "file": f,
                        "snippet": "Unresolved boundary behavior detected in specification",
                        "question": "Should system reject invalid states with an exception or transition to a compensatory state?",
                        "options": ["Raise InvalidStateTransition exception", "Auto-transition to cancelled state with refund"]
                    })
            except Exception:
                pass

    execution_supported = langs.get("Python", 0) > 0
    reason = "Native isolated Python 3 execution runtime active" if execution_supported else "Non-Python runtime not yet configured in isolated execution subsystem"

    return {
        "project_id": project_id,
        "total_files": len(all_files),
        "files": rel_files,
        "languages": langs,
        "primary_language": primary_lang,
        "manifests": manifests,
        "discovered_tests": test_files,
        "has_t2_harness": has_t2_harness,
        "has_t3g_model": has_t3g_model,
        "contract_detected": contract is not None,
        "invariants": invariants,
        "ambiguities": ambiguities,
        "capabilities": {
            "inspection_supported": True,
            "execution_supported": execution_supported,
            "execution_reason": reason
        }
    }
