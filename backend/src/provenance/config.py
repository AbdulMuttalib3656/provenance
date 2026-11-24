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

if not os.getenv('PROVENANCE_SKIP_DOTENV'):
    _load_env_file(ROOT_DIR / '.env')

def _allow_runtime_key_config() -> bool:
    explicit = os.getenv('PROVENANCE_ALLOW_RUNTIME_KEY_CONFIG')
    if explicit is not None:
        return explicit.strip().lower() in ('1', 'true', 'yes')
    env = os.getenv('APP_ENV') or os.getenv('PROVENANCE_ENV', 'development')
    return env.strip().lower() == 'development'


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
    max_execution_timeout_s: int = Field(
        default_factory=lambda: int(os.getenv('PROVENANCE_MAX_EXECUTION_TIMEOUT_S', '60'))
    )
    # Largest accepted request body; must stay above the 10 MB ZIP import limit.
    max_request_bytes: int = Field(
        default_factory=lambda: int(os.getenv('PROVENANCE_MAX_REQUEST_BYTES', str(12 * 1024 * 1024)))
    )
    # Changing the LLM key over HTTP is a local-development convenience only.
    allow_runtime_key_config: bool = Field(default_factory=lambda: _allow_runtime_key_config())
    # "user:password" puts the whole app behind HTTP Basic auth (for public demo deployments).
    basic_auth: str | None = Field(default_factory=lambda: os.getenv('PROVENANCE_BASIC_AUTH') or None)
    # Comma-separated origins allowed to call the API cross-origin. Empty means same-origin only.
    cors_origins: list[str] = Field(default_factory=lambda: [
        o.strip() for o in os.getenv('PROVENANCE_CORS_ORIGINS', '').split(',') if o.strip()
    ])

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

def get_api_key() -> str | None:
    return get_settings().groq_api_key

settings = get_settings()
