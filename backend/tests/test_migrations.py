"""The Alembic migrations must build exactly the schema defined by the models."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

import app.models  # noqa: F401
from app.core.db import Base


def test_migrations_match_models(engine):
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": True})
        diff = compare_metadata(ctx, Base.metadata)
    assert diff == [], f"Model/migration drift: {diff}"


def test_seed_is_idempotent(db):
    from app.content.loader import seed

    report = seed(db)
    assert report.created == {}
