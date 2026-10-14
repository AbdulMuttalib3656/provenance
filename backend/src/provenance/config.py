from __future__ import annotations
import os
from functools import lru_cache
from pathlib import Path
from pydantic import BaseModel, Field

def _find_root() -> Path:
    p = Path(__file__).resolve()
    for parent in p.parents:
        if (parent / 'pyproject.toml').is_file():
            return parent
    return p.parents[3]

ROOT_DIR = _find_root()

class Settings(BaseModel):
    env: str = Field(default_factory=lambda: os.getenv('PROVENANCE_ENV', 'development'))
    host: str = Field(default_factory=lambda: os.getenv('PROVENANCE_HOST', '127.0.0.1'))
    port: int = Field(default_factory=lambda: int(os.getenv('PROVENANCE_PORT', '8000')))
    db_path: Path = Field(default_factory=lambda: Path(os.getenv('PROVENANCE_DB_PATH', str(ROOT_DIR / 'results' / 'provenance.db'))))
    groq_api_key: str | None = Field(default_factory=lambda: os.getenv('GROQ_API_KEY'))
    llm_model: str = Field(default_factory=lambda: os.getenv('PROVENANCE_LLM_MODEL', 'openai/gpt-oss-120b'))
    max_execution_timeout_s: int = 60

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

def get_api_key() -> str | None:
    return get_settings().groq_api_key

settings = get_settings()
