"""Application settings, read from environment variables (see .env.example).

Every tunable lives here so components never hard-code dates, limits or providers.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repository root: apps/api/app/core/config.py -> parents[4]
REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../../.env"), extra="ignore")

    # --- General -------------------------------------------------------------
    app_env: Literal["dev", "test", "prod"] = "dev"
    public_base_url: str = "http://localhost:8080"  # where the web app is reachable
    web_origin: str = "http://localhost:5173"  # CORS allow-origin (comma-separated allowed)
    demo_mode: bool = True  # seed + show the sample org login
    demo_email: str = "demo@dpdplens.local"
    demo_password: str = "demo-lens-2027"  # noqa: S105 - public SAMPLE org login, shown in the UI

    # Most DPDP duties (Rules 3, 5-16, 22, 23) commence 18 months after the Rules were
    # published in the Gazette (G.S.R. 846(E), Gazette dated 13 Nov 2025) -> 13 May 2027.
    # See Rule 1(4) in legal/clauses.json. Kept in config, never hard-coded in components.
    dpdp_duties_effective_date: date = date(2027, 5, 13)

    # --- Database / jobs -----------------------------------------------------
    database_url: str = "postgresql+psycopg://yugabyte:yugabyte@localhost:5433/yugabyte"
    redis_url: str = "redis://localhost:6379/0"
    # rq: jobs go to Redis + worker.py. inline: jobs run in a thread pool inside the API
    # process (used by the single-container hosted demo and by tests).
    jobs_mode: Literal["rq", "inline"] = "rq"

    # --- AI providers --------------------------------------------------------
    offline_mode: bool = False
    # none = deterministic keyword/regex classifier only.
    llm_provider: Literal["none", "anthropic", "openai_compat", "ollama"] = "none"
    llm_model: str = "claude-opus-5-5"
    llm_effort: Literal["low", "medium", "high"] = "low"
    llm_timeout_s: float = 60.0
    llm_max_retries: int = 2
    openai_compat_base_url: str = ""
    openai_compat_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    # hash = deterministic local hashing embedder (no downloads, works offline).
    embed_provider: Literal["hash", "sentence_transformers", "ollama", "openai_compat"] = "hash"
    embed_model: str = "hash-384"  # e.g. sentence-transformers/all-MiniLM-L6-v2
    hash_embed_dim: int = 384  # only for the hash embedder; others read dim from the model

    # --- Security / auth -----------------------------------------------------
    jwt_secret: str = "change-me-in-env"  # noqa: S105 - dev placeholder; refused when APP_ENV=prod
    jwt_ttl_hours: int = 12
    cookie_secure: bool = False
    # Fernet key (urlsafe base64, 32 bytes) for requester contact encryption at rest.
    encryption_key: str = ""
    internal_api_token: str = "change-me-internal"  # noqa: S105 - dev placeholder (n8n -> API); refused in prod
    public_rate_limit_per_min: int = 20
    # Trust the outbound HTTPS proxy (sandbox/dev only): skips the post-connect peer-IP check
    # because the peer is the proxy. Pre-connect DNS checks still run.
    ssrf_trust_proxy: bool = False

    # --- Crawling / uploads --------------------------------------------------
    fetch_timeout_s: float = 15.0
    fetch_max_bytes: int = 5 * 1024 * 1024
    fetch_max_redirects: int = 3
    crawl_max_depth: int = 2
    crawl_max_pages: int = 25
    upload_max_bytes: int = 10 * 1024 * 1024
    ocr_engine: Literal["auto", "paddle", "tesseract", "none"] = "auto"

    # --- Email / workflows ---------------------------------------------------
    email_mode: Literal["smtp", "outbox"] = "outbox"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    mail_from: str = "DPDP Lens <no-reply@dpdplens.local>"
    n8n_webhook_base: str = ""  # e.g. http://n8n:5678/webhook ; empty = API sends mail itself
    internal_scheduler: bool = False  # run reminders/monitors in-process (no n8n)

    # --- Paths -------------------------------------------------------------------
    rules_dir: Path = REPO_ROOT / "rules"
    legal_dir: Path = REPO_ROOT / "legal"
    web_dist_dir: Path = REPO_ROOT / "apps" / "web" / "dist"
    serve_web: bool = False  # FastAPI serves the built SPA (single-container deploy)

    default_request_response_days: int = Field(90, description="Rule 14(3) ceiling for grievances")
    default_purge_after_days: int = 30

    @property
    def llm_enabled(self) -> bool:
        return self.llm_provider != "none"

    @property
    def web_origins(self) -> list[str]:
        return [o.strip() for o in self.web_origin.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
