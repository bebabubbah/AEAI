"""Application configuration.

All configuration is environment-driven (12-factor). Values can be supplied via
real environment variables or a `.env` file in the backend directory. Secrets
must never be committed: see `.env.example` at the repository root.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env"),
        env_prefix="AEAI_",
        extra="ignore",
    )

    env: Literal["development", "test", "production"] = "development"
    app_name: str = "Al Ramsa"

    # Accepts AEAI_DATABASE_URL, or the DATABASE_URL that Railway/Heroku-style hosts inject.
    database_url: str = Field(
        default="postgresql+psycopg://aeai:aeai_dev_password@localhost:5432/aeai",
        validation_alias=AliasChoices("AEAI_DATABASE_URL", "DATABASE_URL"),
    )

    # Public URL of the web frontend (used to build password-reset links).
    frontend_url: str = "http://localhost:3000"
    # Comma-separated or JSON list. Browsers normally reach the API through the frontend's
    # same-origin /api proxy, so CORS only matters for direct API access.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    # Behind a reverse proxy (Vercel rewrite → Railway), the TCP peer is the proxy, not the
    # learner. When true, the client IP for rate limiting is read from X-Forwarded-For.
    trust_proxy_headers: bool = False
    # Per-IP limits are generous because a whole classroom or office often shares one public IP;
    # brute force is mainly stopped by the per-email login limit.
    register_limit_per_hour: int = 60
    login_limit_per_ip_15min: int = 100
    login_limit_per_email_15min: int = 8

    # Sessions
    session_cookie_name: str = "aeai_session"
    csrf_cookie_name: str = "aeai_csrf"
    session_ttl_hours: int = 24 * 14
    cookie_secure: bool = False
    password_reset_ttl_minutes: int = 30

    # Email delivery for password reset: "console" writes to log + var/outbox, "smtp" sends.
    email_backend: Literal["console", "smtp"] = "console"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "Al Ramsa <no-reply@localhost>"
    smtp_starttls: bool = True

    # Content visibility. When true, learners can see content that is still awaiting
    # native-speaker review (clearly badged in the UI). Must be false in production
    # unless the operator deliberately opts in.
    preview_unreviewed_content: bool = True

    # AI inference. "none" = deterministic Al Ramsa tutor only (always available).
    ai_provider: Literal["none", "ollama"] = "none"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3.5:2b-q4_K_M"
    ollama_timeout_seconds: float = 60.0

    # Media storage
    media_dir: Path = BACKEND_DIR / "var" / "media"
    outbox_dir: Path = BACKEND_DIR / "var" / "outbox"
    max_audio_upload_mb: int = 10

    # Billing: development mode records clearly-labelled non-payment subscriptions.
    billing_dev_mode: bool = True

    # Entitlements
    free_tutor_messages_per_day: int = 25
    premium_tutor_messages_per_day: int = 400

    @field_validator("database_url", mode="after")
    @classmethod
    def _sqlalchemy_scheme(cls, v: str) -> str:
        # Hosting providers hand out postgres:// or postgresql:// URLs; we use the psycopg 3 driver.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix) :]
        return v

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                import json

                return json.loads(v)
            return [o.strip().rstrip("/") for o in v.split(",") if o.strip()]
        return v

    @model_validator(mode="after")
    def _production_guards(self) -> Settings:
        if self.env == "production":
            problems = []
            if not self.cookie_secure:
                problems.append("AEAI_COOKIE_SECURE must be true")
            if "aeai_dev_password" in self.database_url or "@localhost" in self.database_url:
                problems.append("AEAI_DATABASE_URL / DATABASE_URL must point at the production database")
            if not self.frontend_url.startswith("https://"):
                problems.append("AEAI_FRONTEND_URL must be the public https:// URL of the frontend")
            if problems:
                raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self

    @property
    def password_reset_email_enabled(self) -> bool:
        """Whether reset emails actually reach users (console mode only works on a developer machine)."""
        return (self.email_backend == "smtp" and bool(self.smtp_host)) or not self.is_production

    @property
    def is_production(self) -> bool:
        return self.env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
