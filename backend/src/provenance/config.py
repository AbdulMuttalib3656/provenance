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

# Load .env without requiring external dependencies
def _load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    try:
        content = path.read_text(encoding='utf-8')
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            k = k.strip()
            v = v.strip().strip('\'"')
            if k and k not in os.environ:
                os.environ[k] = v
    except Exception:
        pass

_load_env_file(ROOT_DIR / '.env')

class Settings(BaseModel):
    env: str = Field(default_factory=lambda: os.getenv('APP_ENV') or os.getenv('PROVENANCE_ENV', 'development'))
    host: str = Field(default_factory=lambda: os.getenv('HOST') or os.getenv('PROVENANCE_HOST', '127.0.0.1'))
    port: int = Field(default_factory=lambda: int(os.getenv('PORT') or os.getenv('PROVENANCE_PORT', '8000')))
    secret_key: str | None = Field(default_factory=lambda: os.getenv('SECRET_KEY'))
    db_path: Path = Field(default_factory=lambda: Path(os.getenv('PROVENANCE_DB_PATH', str(ROOT_DIR / 'results' / 'provenance.db'))))
    groq_api_key: str | None = Field(default_factory=lambda: os.getenv('GROQ_API_KEY'))
    gemini_api_key: str | None = Field(default_factory=lambda: os.getenv('GEMINI_API_KEY'))
    llm_provider: str | None = Field(default_factory=lambda: os.getenv('LLM_PROVIDER'))
    llm_model: str = Field(default_factory=lambda: os.getenv('LLM_MODEL') or os.getenv('PROVENANCE_LLM_MODEL', 'openai/gpt-oss-120b'))
    max_execution_timeout_s: int = 60

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

def get_api_key() -> str | None:
    return get_settings().groq_api_key

settings = get_settings()
