from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class InvariantDefinition(BaseModel):
    id: str
    description: str = ""
    expected: bool | str = True

class Contract(BaseModel):
    project: dict = Field(default_factory=dict)
    invariants: list[InvariantDefinition] = Field(default_factory=list)
    bounds: dict = Field(default_factory=dict)

def load_contract(contract_path: Path | str) -> Contract | None:
    p = Path(contract_path).resolve()
    if not p.is_file():
        return None
    try:
        raw = yaml.safe_load(p.read_text(encoding='utf-8')) or {}
        invs = [InvariantDefinition(**i) if isinstance(i, dict) else InvariantDefinition(id=str(i)) for i in raw.get('invariants', [])]
        return Contract(project=raw.get('project', {}), invariants=invs, bounds=raw.get('bounds', {}))
    except Exception:
        return None
