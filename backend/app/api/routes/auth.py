from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.deps import DB, CurrentUser
from app.api.serializers import me_payload
from app.core.config import get_settings
from app.core.security import new_token, rate_limiter, verify_password
from app.schemas.common import ChangePasswordIn, ForgotPasswordIn, LoginIn, RegisterIn, ResetPasswordIn
from app.services import accounts

router = APIRouter(prefix="/auth", tags=["auth"])

GENERIC_LOGIN_ERROR = "Incorrect email or password."


def _client_ip(request: Request) -> str:
    if get_settings().trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        first = forwarded.split(",")[0].strip()
        if first:
            return first
        real = request.headers.get("x-real-ip", "").strip()
        if real:
            return real
    return request.client.host if request.client else "unknown"


def _limit(request: Request, bucket: str, limit: int, window: float, extra: str = "") -> None:
    if not rate_limiter.allow(f"{bucket}:{_client_ip(request)}:{extra}", limit, window):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Please wait and try again."
        )


def _set_auth_cookies(response: Response, token: str) -> None:
    s = get_settings()
    max_age = s.session_ttl_hours * 3600
    response.set_cookie(
        s.session_cookie_name,
        token,
        max_age=max_age,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path="/",
    )
    # Readable by the frontend for double-submit CSRF protection.
    response.set_cookie(
        s.csrf_cookie_name,
        new_token(),
        max_age=max_age,
        httponly=False,
        secure=s.cookie_secure,
        samesite="lax",
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(s.session_cookie_name, path="/")
    response.delete_cookie(s.csrf_cookie_name, path="/")


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, response: Response, db: DB) -> dict:
    _limit(request, "register", get_settings().register_limit_per_hour, 3600)
    if accounts.get_user_by_email(db, body.email):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An account with this email already exists. Try signing in."
        )
    user = accounts.create_user(db, email=body.email, password=body.password, display_name=body.display_name)
    if body.timezone:
        user.profile.timezone = body.timezone
    token = accounts.create_session(db, user, request.headers.get("user-agent"))
    db.commit()
    _set_auth_cookies(response, token)
    return me_payload(db, user)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: DB) -> dict:
    s = get_settings()
    _limit(request, "login", s.login_limit_per_ip_15min, 900)
    _limit(request, "login-email", s.login_limit_per_email_15min, 900, body.email.lower())
    user = accounts.authenticate(db, body.email, body.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, GENERIC_LOGIN_ERROR)
    token = accounts.create_session(db, user, request.headers.get("user-agent"))
    db.commit()
    _set_auth_cookies(response, token)
    return me_payload(db, user)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: DB, _user: CurrentUser) -> Response:
    token = request.cookies.get(get_settings().session_cookie_name)
    if token:
        accounts.revoke_session(db, token)
        db.commit()
    _clear_auth_cookies(response)
    response.status_code = 204
    return response


@router.get("/me")
def me(db: DB, user: CurrentUser) -> dict:
    return me_payload(db, user)


@router.post("/forgot-password", status_code=202)
def forgot_password(body: ForgotPasswordIn, request: Request, db: DB) -> dict:
    _limit(request, "forgot", 5, 3600, body.email.lower())
    accounts.request_password_reset(db, body.email)
    db.commit()
    return {"message": "If an account exists for that email, we've sent a link to reset the password."}


@router.post("/reset-password")
def reset_password(body: ResetPasswordIn, request: Request, db: DB) -> dict:
    _limit(request, "reset", 10, 3600)
    user = accounts.reset_password(db, body.token, body.password)
    if user is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "This reset link is invalid or has expired. Request a new one."
        )
    db.commit()
    return {"message": "Your password has been changed. You can now sign in."}


@router.post("/change-password")
def change_password(body: ChangePasswordIn, request: Request, db: DB, user: CurrentUser) -> dict:
    _limit(request, "change-pw", 10, 3600, str(user.id))
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your current password is incorrect.")
    from app.core.security import hash_password

    user.password_hash = hash_password(body.new_password)
    accounts.revoke_all_sessions(db, user, except_session_id=getattr(request.state, "auth_session_id", None))
    db.commit()
    return {"message": "Password updated. Other devices have been signed out."}
