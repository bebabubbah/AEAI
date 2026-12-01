from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    DUMMY_HASH,
    hash_password,
    hash_token,
    needs_rehash,
    new_token,
    verify_password,
)
from app.models import AuthSession, PasswordResetToken, Profile, Streak, User, UserPreferences
from app.models.enums import Role
from app.services.email import send_email

log = logging.getLogger("aeai.accounts")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == normalize_email(email)))


def create_user(
    db: Session, *, email: str, password: str, display_name: str, role: Role = Role.STUDENT
) -> User:
    user = User(email=normalize_email(email), password_hash=hash_password(password), role=role.value)
    user.profile = Profile(display_name=display_name.strip())
    user.preferences = UserPreferences()
    db.add(user)
    db.flush()
    db.add(Streak(user_id=user.id))
    db.flush()
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if user is None:
        verify_password(password, DUMMY_HASH)  # equalise timing to avoid account enumeration
        return None
    if not verify_password(password, user.password_hash) or not user.is_active:
        return None
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    return user


def create_session(db: Session, user: User, user_agent: str | None) -> str:
    token = new_token()
    settings = get_settings()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + timedelta(hours=settings.session_ttl_hours),
            user_agent=(user_agent or "")[:255] or None,
        )
    )
    user.last_login_at = datetime.now(UTC)
    return token


def revoke_session(db: Session, token: str) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.token_hash == hash_token(token), AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def revoke_all_sessions(db: Session, user: User, except_session_id: int | None = None) -> None:
    stmt = update(AuthSession).where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
    if except_session_id is not None:
        stmt = stmt.where(AuthSession.id != except_session_id)
    db.execute(stmt.values(revoked_at=datetime.now(UTC)))


def request_password_reset(db: Session, email: str) -> None:
    """Always behaves the same externally whether or not the account exists."""
    user = get_user_by_email(db, email)
    if user is None or not user.is_active:
        log.info("Password reset requested for unknown/inactive email")
        return
    settings = get_settings()
    # Invalidate any outstanding tokens for this user.
    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=datetime.now(UTC))
    )
    token = new_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + timedelta(minutes=settings.password_reset_ttl_minutes),
        )
    )
    link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"
    send_email(
        to=user.email,
        subject="Reset your Al Ramsa password",
        body=(
            f"Hello {user.profile.display_name},\n\n"
            f"Use this link to choose a new Al Ramsa password. It expires in {settings.password_reset_ttl_minutes} minutes:\n\n"
            f"{link}\n\nIf you didn't ask for this, you can ignore this email.\n"
        ),
    )


def reset_password(db: Session, token: str, new_password: str) -> User | None:
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token)))
    if row is None or row.used_at is not None:
        return None
    expires = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=UTC)
    if expires < datetime.now(UTC):
        return None
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        return None
    row.used_at = datetime.now(UTC)
    user.password_hash = hash_password(new_password)
    revoke_all_sessions(db, user)
    return user
