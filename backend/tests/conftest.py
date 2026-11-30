"""Test fixtures. Tests run against a real PostgreSQL database (AEAI_TEST_DATABASE_URL,
default: local `aeai_test`) built with the Alembic migrations, then seeded with the curriculum."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

TEST_DB = os.environ.get(
    "AEAI_TEST_DATABASE_URL", "postgresql+psycopg://aeai:aeai_dev_password@localhost:5432/aeai_test"
)
_tmp = Path(tempfile.mkdtemp(prefix="aeai-test-"))
os.environ.update(
    {
        "AEAI_ENV": "test",
        "AEAI_DATABASE_URL": TEST_DB,
        "AEAI_AI_PROVIDER": "none",
        "AEAI_MEDIA_DIR": str(_tmp / "media"),
        "AEAI_OUTBOX_DIR": str(_tmp / "outbox"),
        "AEAI_PREVIEW_UNREVIEWED_CONTENT": "true",
        "AEAI_BILLING_DEV_MODE": "true",
    }
)

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from alembic import command  # noqa: E402
from app.core.db import set_engine  # noqa: E402
from app.core.security import rate_limiter  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


def _reset_schema(engine) -> None:  # type: ignore[no-untyped-def]
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


def run_migrations(url: str) -> None:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["url"] = url
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def engine():  # type: ignore[no-untyped-def]
    eng = create_engine(TEST_DB, future=True)
    _reset_schema(eng)
    run_migrations(TEST_DB)
    set_engine(eng)
    from app.content.loader import seed

    with Session(eng) as db:
        seed(db)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine) -> Iterator[Session]:  # type: ignore[no-untyped-def]
    with Session(engine, expire_on_commit=False) as s:
        yield s


@pytest.fixture(autouse=True)
def _no_rate_limits() -> Iterator[None]:
    rate_limiter.reset()
    yield
    rate_limiter.reset()


class ApiClient:
    """TestClient wrapper that sends the CSRF header like the real frontend does."""

    def __init__(self, client: TestClient):
        self.c = client

    def _headers(self) -> dict[str, str]:
        token = self.c.cookies.get("aeai_csrf")
        return {"X-CSRF-Token": token} if token else {}

    def get(self, url: str, **kw):  # type: ignore[no-untyped-def]
        return self.c.get(url, **kw)

    def post(self, url: str, json=None, **kw):  # type: ignore[no-untyped-def]
        return self.c.post(url, json=json, headers={**self._headers(), **kw.pop("headers", {})}, **kw)

    def patch(self, url: str, json=None, **kw):  # type: ignore[no-untyped-def]
        return self.c.patch(url, json=json, headers={**self._headers(), **kw.pop("headers", {})}, **kw)

    def delete(self, url: str, **kw):  # type: ignore[no-untyped-def]
        return self.c.delete(url, headers={**self._headers(), **kw.pop("headers", {})}, **kw)


@pytest.fixture()
def api(engine) -> Iterator[ApiClient]:  # type: ignore[no-untyped-def]
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield ApiClient(c)


_counter = {"n": 0}


def unique_email(prefix: str = "learner") -> str:
    _counter["n"] += 1
    return f"{prefix}{_counter['n']}-{os.getpid()}@aeai-tests.dev"


def register(
    api: ApiClient,
    email: str | None = None,
    password: str = "correct horse battery",  # noqa: S107
    name: str = "Test Learner",
):  # type: ignore[no-untyped-def]
    email = email or unique_email()
    r = api.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": name,
            "accept_terms": True,
            "timezone": "Asia/Dubai",
        },
    )
    assert r.status_code == 201, r.text
    return email, r.json()


def onboard(api: ApiClient, **overrides):  # type: ignore[no-untyped-def]
    body = {
        "native_language": "en",
        "explanation_language": "en",
        "prior_arabic": "none",
        "self_reported_level": "new",
        "motivation": "living_in_uae",
        "script_preference": "both",
        "daily_goal_minutes": 10,
        **overrides,
    }
    r = api.post("/api/me/onboarding", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def make_staff(db: Session, email: str, role: str) -> None:
    from app.services.accounts import get_user_by_email

    user = get_user_by_email(db, email)
    assert user is not None
    user.role = role
    db.commit()
