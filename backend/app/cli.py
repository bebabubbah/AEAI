"""Al Ramsa management CLI.

Usage (from backend/):
    uv run python -m app.cli predeploy            # migrations + seed (hosting release step)
    uv run python -m app.cli seed [--update]
    uv run python -m app.cli create-admin --email you@example.com [--name "Your Name"]
    uv run python -m app.cli set-role --email someone@example.com --role language_reviewer
    uv run python -m app.cli set-password --email someone@example.com
    uv run python -m app.cli content-report
"""

from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import func, select

from app.core.db import session_factory
from app.core.security import hash_password, password_problems
from app.models import Exercise, Lesson, User, VocabularyItem
from app.models.enums import Role


def cmd_seed(args: argparse.Namespace) -> int:
    from app.content.loader import seed

    with session_factory()() as db:
        report = seed(db, update=args.update)
    print("Created:", report.created or "nothing new")
    if args.update:
        print("Updated:", report.updated)
    print("All seeded language content has status 'awaiting_review' (not native-speaker verified).")
    return 0


def cmd_predeploy(_: argparse.Namespace) -> int:
    """Release step for hosting platforms: apply migrations, then load seed content (idempotent)."""
    from alembic.config import Config

    from alembic import command
    from app.core.config import BACKEND_DIR

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(cfg, "head")
    print("Migrations applied.")
    return cmd_seed(argparse.Namespace(update=False))


def cmd_create_admin(args: argparse.Namespace) -> int:
    from app.services.accounts import create_user

    password = args.password or getpass.getpass("Password (min 10 chars): ")
    problems = password_problems(password)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    with session_factory()() as db:
        existing = db.scalar(select(User).where(func.lower(User.email) == args.email.lower()))
        if existing:
            existing.role = Role.ADMIN.value
            existing.password_hash = hash_password(password)
            db.commit()
            print(f"Updated existing user {existing.email} to administrator.")
            return 0
        user = create_user(
            db,
            email=args.email,
            password=password,
            display_name=args.name or "Administrator",
            role=Role.ADMIN,
        )
        user.preferences.onboarding_completed = True
        db.commit()
        print(f"Administrator {user.email} created.")
    return 0


def cmd_set_role(args: argparse.Namespace) -> int:
    with session_factory()() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == args.email.lower()))
        if not user:
            print("No such user", file=sys.stderr)
            return 1
        user.role = Role(args.role).value
        db.commit()
        print(f"{user.email} is now {user.role}.")
    return 0


def cmd_set_password(args: argparse.Namespace) -> int:
    """Support tool while email delivery isn't configured: set a user's password directly."""
    from app.services.accounts import revoke_all_sessions

    password = args.password or getpass.getpass("New password (min 10 chars): ")
    problems = password_problems(password)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    with session_factory()() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == args.email.lower()))
        if not user:
            print("No such user", file=sys.stderr)
            return 1
        user.password_hash = hash_password(password)
        revoke_all_sessions(db, user)
        db.commit()
        print(f"Password updated for {user.email}; existing sessions signed out.")
    return 0


def cmd_content_report(_: argparse.Namespace) -> int:
    with session_factory()() as db:
        for model in (Lesson, VocabularyItem, Exercise):
            rows = db.execute(select(model.status, func.count()).group_by(model.status)).all()
            print(f"{model.__tablename__}: " + ", ".join(f"{s}={n}" for s, n in rows))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aeai")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("seed", help="Load curriculum content from JSON files")
    p.add_argument("--update", action="store_true", help="Resync existing rows from the files")
    p.set_defaults(func=cmd_seed)
    p = sub.add_parser("predeploy", help="Apply migrations and seed content (run before each deploy)")
    p.set_defaults(func=cmd_predeploy)
    p = sub.add_parser("create-admin", help="Create (or promote) an administrator account")
    p.add_argument("--email", required=True)
    p.add_argument("--name")
    p.add_argument("--password", help="Omit to be prompted securely")
    p.set_defaults(func=cmd_create_admin)
    p = sub.add_parser("set-role", help="Change a user's role")
    p.add_argument("--email", required=True)
    p.add_argument("--role", required=True, choices=[r.value for r in Role])
    p.set_defaults(func=cmd_set_role)
    p = sub.add_parser("set-password", help="Set a user's password (support use)")
    p.add_argument("--email", required=True)
    p.add_argument("--password", help="Omit to be prompted securely")
    p.set_defaults(func=cmd_set_password)
    p = sub.add_parser("content-report", help="Show content counts by review status")
    p.set_defaults(func=cmd_content_report)
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
