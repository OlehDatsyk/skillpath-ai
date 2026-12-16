"""Application settings, loaded from environment variables (and an optional .env file).

Nothing here is a secret by default: every key, password and token comes from the environment.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Refused when APP_ENV=production (see _checks).
DEV_JWT_SECRET = "dev-only-insecure-secret-change-me-0123456789"  # noqa: S105

AIProviderName = Literal["auto", "none", "openai", "anthropic", "gemini"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "SkillPath AI"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    run_migrations_on_start: bool = False

    # Database
    database_url: str = "postgresql+psycopg://skillpath:skillpath@127.0.0.1:5469/skillpath"
    db_pool_size: int = 5
    db_max_overflow: int = 5
    # Optional: keep every SkillPath table in its own schema, to share one database with another app.
    db_schema: str | None = None

    # Auth
    jwt_secret_key: str = DEV_JWT_SECRET
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    registration_enabled: bool = True
    cookie_secure: bool | None = None

    # URLs / CORS
    frontend_url: str = "http://localhost:5173"
    backend_url: str = "http://localhost:8000"
    cors_origins: str = ""
    frontend_dist: str | None = None
    render_external_url: str | None = None

    # ---- Evidence uploads (stored in PostgreSQL; Render's free plan has no persistent disk) ----
    max_upload_bytes: int = Field(default=2 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)
    max_files_per_user: int = Field(default=30, ge=1, le=10_000)
    max_storage_bytes_per_user: int = Field(default=20 * 1024 * 1024, ge=1024 * 1024)
    # Server-wide cap on stored evidence files (0 = no cap). Protects a small or shared database.
    max_total_storage_bytes: int = Field(default=0, ge=0)

    # ---- Size limits (large roadmaps and long profiles stay bounded) ----
    max_user_skills: int = Field(default=300, ge=10)
    max_roadmaps_per_user: int = Field(default=20, ge=1)
    max_tasks_per_roadmap: int = Field(default=600, ge=20)
    max_projects_per_user: int = Field(default=100, ge=1)
    max_quizzes_per_user: int = Field(default=500, ge=10)

    # ---- AI (optional; the app works fully without any key) ----
    # "auto" uses the first provider with a key; "none" disables AI entirely.
    ai_provider: AIProviderName = "auto"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"
    # Anthropic only: if the model declines, the API retries on Anthropic's fallback model in the same call.
    anthropic_refusal_fallback: bool = True
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    ai_timeout_seconds: float = 60.0
    ai_max_retries: int = 2
    ai_max_output_tokens: int = 3000
    ai_max_input_chars: int = 6000
    ai_requests_per_day_per_user: int = 40

    rate_limit_enabled: bool = True

    @field_validator("db_schema")
    @classmethod
    def _check_schema(cls, value: str | None) -> str | None:
        value = (value or "").strip()
        if not value:
            return None
        if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", value) or value.startswith("pg_"):
            raise ValueError("DB_SCHEMA must be a lowercase PostgreSQL identifier (letters, digits, _)")
        return value

    def db_connect_args(self) -> dict[str, str]:
        """psycopg connection arguments: every connection works inside DB_SCHEMA when it is set."""
        return {"options": f"-csearch_path={self.db_schema}"} if self.db_schema else {}

    @field_validator("database_url")
    @classmethod
    def _normalise_db_url(cls, value: str) -> str:
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @model_validator(mode="after")
    def _render_defaults(self) -> Settings:
        if self.render_external_url:
            url = self.render_external_url.rstrip("/")
            if "frontend_url" not in self.model_fields_set:
                self.frontend_url = url
            if "backend_url" not in self.model_fields_set:
                self.backend_url = url
        return self

    @model_validator(mode="after")
    def _checks(self) -> Settings:
        if self.app_env == "production":
            if self.jwt_secret_key == DEV_JWT_SECRET or len(self.jwt_secret_key) < 32:
                raise ValueError("JWT_SECRET_KEY must be set to a random value of at least 32 characters")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production or self.backend_url.startswith("https://")

    @property
    def allowed_origins(self) -> list[str]:
        origins = {self.frontend_url.rstrip("/")}
        origins.update(o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip())
        return sorted(o for o in origins if o)


@lru_cache
def get_settings() -> Settings:
    return Settings()
