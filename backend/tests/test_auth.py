import email as email_lib
import re
from email import policy as email_policy

from app.core.config import get_settings
from tests.conftest import ApiClient, register, unique_email


def test_register_login_logout(api: ApiClient):
    email, me = register(api)
    assert me["email"] == email and me["role"] == "student" and me["plan"] == "free"
    assert me["preferences"]["onboarding_completed"] is False
    assert api.get("/api/auth/me").status_code == 200
    assert api.post("/api/auth/logout").status_code == 204
    assert api.get("/api/auth/me").status_code == 401
    r = api.post("/api/auth/login", json={"email": email.upper(), "password": "correct horse battery"})
    assert r.status_code == 200
    assert api.get("/api/auth/me").json()["email"] == email


def test_session_cookie_is_httponly(api: ApiClient):
    email = unique_email()
    r = api.post(
        "/api/auth/register",
        json={"email": email, "password": "correct horse battery", "display_name": "X", "accept_terms": True},
    )
    cookies = r.headers.get_list("set-cookie")
    session = next(c for c in cookies if c.startswith("aeai_session="))
    assert "HttpOnly" in session and "SameSite=lax" in session
    csrf = next(c for c in cookies if c.startswith("aeai_csrf="))
    assert "HttpOnly" not in csrf


def test_duplicate_email_rejected(api: ApiClient):
    email, _ = register(api)
    api.post("/api/auth/logout")
    r = api.post(
        "/api/auth/register",
        json={"email": email, "password": "another good password", "display_name": "Y", "accept_terms": True},
    )
    assert r.status_code == 409


def test_registration_validation(api: ApiClient):
    r = api.post(
        "/api/auth/register",
        json={"email": "not-an-email", "password": "short", "display_name": "", "accept_terms": False},
    )
    assert r.status_code == 422
    fields = {e["field"] for e in r.json()["detail"]}
    assert {"email", "password", "display_name", "accept_terms"} <= fields


def test_wrong_password_generic_error(api: ApiClient):
    email, _ = register(api)
    api.post("/api/auth/logout")
    r1 = api.post("/api/auth/login", json={"email": email, "password": "wrong password!!"})
    r2 = api.post("/api/auth/login", json={"email": "nobody@aeai-tests.dev", "password": "wrong password!!"})
    assert r1.status_code == r2.status_code == 401
    assert r1.json() == r2.json()


def test_login_rate_limited(api: ApiClient):
    email, _ = register(api)
    api.post("/api/auth/logout")
    codes = [
        api.post("/api/auth/login", json={"email": email, "password": "wrong password!!"}).status_code
        for _ in range(10)
    ]
    assert 429 in codes


def test_csrf_required_for_authenticated_mutations(api: ApiClient):
    register(api)
    r = api.c.patch("/api/me/profile", json={"bio": "hi"})  # raw client: no CSRF header
    assert r.status_code == 403
    r = api.c.patch("/api/me/profile", json={"bio": "hi"}, headers={"X-CSRF-Token": "forged"})
    assert r.status_code == 403
    assert api.patch("/api/me/profile", json={"bio": "hi"}).status_code == 200


def test_password_reset_flow(api: ApiClient):
    email, _ = register(api)
    api.post("/api/auth/logout")
    outbox = get_settings().outbox_dir
    before = set(outbox.glob("*.eml")) if outbox.exists() else set()
    r = api.post("/api/auth/forgot-password", json={"email": email})
    assert r.status_code == 202
    # Same response for unknown emails (no account enumeration)
    assert api.post("/api/auth/forgot-password", json={"email": "ghost@aeai-tests.dev"}).json() == r.json()
    new = sorted(set(outbox.glob("*.eml")) - before)
    assert len(new) == 1
    msg = email_lib.message_from_string(new[0].read_text(), policy=email_policy.default)
    body = msg.get_content()
    token = re.search(r"token=([A-Za-z0-9_\-]+)", body).group(1)
    assert (
        api.post(
            "/api/auth/reset-password", json={"token": token, "password": "brand new password 1"}
        ).status_code
        == 200
    )
    # token is single-use
    assert (
        api.post(
            "/api/auth/reset-password", json={"token": token, "password": "brand new password 2"}
        ).status_code
        == 400
    )
    assert (
        api.post("/api/auth/login", json={"email": email, "password": "correct horse battery"}).status_code
        == 401
    )
    assert (
        api.post("/api/auth/login", json={"email": email, "password": "brand new password 1"}).status_code
        == 200
    )


def test_change_password(api: ApiClient):
    email, _ = register(api)
    r = api.post(
        "/api/auth/change-password",
        json={"current_password": "nope nope nope", "new_password": "fresh password 99"},
    )
    assert r.status_code == 400
    r = api.post(
        "/api/auth/change-password",
        json={"current_password": "correct horse battery", "new_password": "fresh password 99"},
    )
    assert r.status_code == 200
    api.post("/api/auth/logout")
    assert (
        api.post("/api/auth/login", json={"email": email, "password": "fresh password 99"}).status_code == 200
    )


def test_preferences_validation_and_update(api: ApiClient):
    register(api)
    assert api.patch("/api/me/preferences", json={"interface_language": "xx"}).status_code == 422
    assert api.patch("/api/me/preferences", json={"daily_goal_minutes": 7}).status_code == 422
    r = api.patch("/api/me/preferences", json={"script_preference": "latin", "daily_goal_minutes": 20})
    assert r.status_code == 200
    assert r.json()["preferences"]["script_preference"] == "latin"
    assert r.json()["preferences"]["daily_goal_minutes"] == 20
