from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import constant_time_equals, hash_token
from app.models import AuthSession, User
from app.models.enums import Role

DB = Annotated[Session, Depends(get_db)]

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _as_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def get_optional_user(request: Request, db: DB) -> User | None:
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    if session is None or session.revoked_at is not None:
        return None
    if _as_aware(session.expires_at) < datetime.now(UTC):
        return None
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        return None
    request.state.auth_session_id = session.id
    return user


def verify_csrf(request: Request) -> None:
    """Double-submit CSRF protection for cookie-authenticated, state-changing requests."""
    if request.method in SAFE_METHODS:
        return
    settings = get_settings()
    if not request.cookies.get(settings.session_cookie_name):
        return  # unauthenticated requests carry no ambient authority
    cookie = request.cookies.get(settings.csrf_cookie_name, "")
    header = request.headers.get("x-csrf-token", "")
    if not cookie or not header or not constant_time_equals(cookie, header):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "CSRF token missing or invalid")


def get_current_user(
    user: Annotated[User | None, Depends(get_optional_user)],
    _csrf: Annotated[None, Depends(verify_csrf)],
) -> User:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role) -> Callable[[User], User]:
    allowed = {r.value for r in roles} | {Role.ADMIN.value}

    def _dep(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
        return user

    return _dep


EditorUser = Annotated[User, Depends(require_roles(Role.CONTENT_EDITOR, Role.LANGUAGE_REVIEWER))]
ReviewerUser = Annotated[User, Depends(require_roles(Role.LANGUAGE_REVIEWER))]
AdminUser = Annotated[User, Depends(require_roles())]
