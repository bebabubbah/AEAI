"""Production / hosting configuration (Railway + Vercel)."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.security import rate_limiter
from tests.conftest import ApiClient

PROD = {
    "AEAI_ENV": "production",
    "AEAI_COOKIE_SECURE": "true",
    "AEAI_FRONTEND_URL": "https://aeai-demo.vercel.app",
}


def make(monkeypatch, **env: str) -> Settings:
    for k in ("AEAI_DATABASE_URL", "DATABASE_URL"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return Settings(_env_file=None)  # type: ignore[call-arg]


def test_railway_database_url_is_accepted_and_normalised(monkeypatch):
    s = make(monkeypatch, DATABASE_URL="postgresql://u:p@db.railway.internal:5432/railway")
    assert s.database_url == "postgresql+psycopg://u:p@db.railway.internal:5432/railway"
    s = make(monkeypatch, DATABASE_URL="postgres://u:p@h:5432/d")
    assert s.database_url.startswith("postgresql+psycopg://")
    # AEAI_DATABASE_URL wins when both are set
    s = make(monkeypatch, DATABASE_URL="postgresql://a@x/y", AEAI_DATABASE_URL="postgresql+psycopg://b@z/w")
    assert s.database_url == "postgresql+psycopg://b@z/w"


def test_cors_origins_comma_or_json(monkeypatch):
    s = make(monkeypatch, AEAI_CORS_ORIGINS="https://a.vercel.app/, https://b.example")
    assert s.cors_origins == ["https://a.vercel.app", "https://b.example"]
    s = make(monkeypatch, AEAI_CORS_ORIGINS='["https://c.example"]')
    assert s.cors_origins == ["https://c.example"]


def test_production_refuses_unsafe_settings(monkeypatch):
    with pytest.raises(ValidationError, match="COOKIE_SECURE"):
        make(
            monkeypatch,
            **{**PROD, "AEAI_COOKIE_SECURE": "false"},
            DATABASE_URL="postgresql://u:p@prod-db:5432/x",
        )
    with pytest.raises(ValidationError, match="production database"):
        make(monkeypatch, **PROD)  # falls back to the local dev database URL
    with pytest.raises(ValidationError, match="FRONTEND_URL"):
        make(
            monkeypatch,
            **{**PROD, "AEAI_FRONTEND_URL": "http://localhost:3000"},
            DATABASE_URL="postgresql://u:p@prod-db:5432/x",
        )
    ok = make(monkeypatch, **PROD, DATABASE_URL="postgresql://u:p@prod-db:5432/x")
    assert ok.is_production and not ok.password_reset_email_enabled  # console email can't reach users
    smtp = make(
        monkeypatch,
        **PROD,
        DATABASE_URL="postgresql://u:p@prod-db:5432/x",
        AEAI_EMAIL_BACKEND="smtp",
        AEAI_SMTP_HOST="smtp.example.com",
    )
    assert smtp.password_reset_email_enabled


def test_meta_endpoint_is_public_and_non_sensitive(api: ApiClient):
    data = api.get("/api/meta").json()
    assert set(data) == {
        "environment",
        "password_reset_email",
        "preview_unreviewed_content",
        "billing_dev_mode",
    }


def test_rate_limit_uses_forwarded_client_ip_behind_proxy(api: ApiClient, monkeypatch):
    """Behind Vercel all requests share the proxy's IP; limits must apply per learner."""
    monkeypatch.setattr(get_settings(), "trust_proxy_headers", True)
    monkeypatch.setattr(get_settings(), "login_limit_per_ip_15min", 20)
    rate_limiter.reset()
    body = {"email": "nobody@aeai-tests.dev", "password": "wrong password!!"}
    # Learner A exhausts the per-IP login limit (20/15 min) …
    codes_a = [
        api.post(
            "/api/auth/login",
            json={**body, "email": f"a{i}@aeai-tests.dev"},
            headers={"X-Forwarded-For": "203.0.113.7, 76.76.21.21"},
        ).status_code
        for i in range(21)
    ]
    assert codes_a[-1] == 429
    # … while learner B, arriving through the same proxy, is unaffected.
    r = api.post("/api/auth/login", json=body, headers={"X-Forwarded-For": "198.51.100.9, 76.76.21.21"})
    assert r.status_code == 401
