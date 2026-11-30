from __future__ import annotations

from typing import Any, Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import MAX_PASSWORD_LENGTH, password_problems
from app.models.enums import LEVEL_ORDER, ScriptPreference

SUPPORTED_INTERFACE_LANGUAGES = {"en"}
SUPPORTED_EXPLANATION_LANGUAGES = {"en"}
_TIMEZONES = available_timezones()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _check_password(value: str) -> str:
    problems = password_problems(value)
    if problems:
        raise ValueError(" ".join(problems))
    return value


class RegisterIn(StrictModel):
    email: EmailStr
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)
    display_name: str = Field(min_length=1, max_length=80)
    timezone: str | None = None
    accept_terms: bool

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _check_password(v)

    @field_validator("accept_terms")
    @classmethod
    def _terms(cls, v: bool) -> bool:
        if not v:
            raise ValueError("You must accept the terms to create an account.")
        return v

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str | None) -> str | None:
        return v if v in _TIMEZONES else None


class LoginIn(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class ForgotPasswordIn(StrictModel):
    email: EmailStr


class ResetPasswordIn(StrictModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _check_password(v)


class ChangePasswordIn(StrictModel):
    current_password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
    new_password: str = Field(max_length=MAX_PASSWORD_LENGTH)

    @field_validator("new_password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _check_password(v)


class ProfileIn(StrictModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    bio: str | None = Field(default=None, max_length=500)
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    timezone: str | None = None

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str | None) -> str | None:
        if v is not None and v not in _TIMEZONES:
            raise ValueError("Unknown timezone")
        return v


LanguageCode = str


class PreferencesIn(StrictModel):
    native_language: str | None = Field(
        default=None, max_length=16, pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})?$"
    )
    interface_language: str | None = None
    explanation_language: str | None = None
    prior_arabic: Literal["none", "some_msa", "other_dialect", "some_emirati", "fluent_other"] | None = None
    self_reported_level: Literal["new", *LEVEL_ORDER] | None = None  # type: ignore[valid-type]
    motivation: (
        Literal["living_in_uae", "work", "study", "travel", "family_friends", "culture", "heritage", "other"]
        | None
    ) = None
    script_preference: ScriptPreference | None = None
    daily_goal_minutes: Literal[5, 10, 15, 20, 30] | None = None

    @field_validator("interface_language")
    @classmethod
    def _ui_lang(cls, v: str | None) -> str | None:
        if v is not None and v not in SUPPORTED_INTERFACE_LANGUAGES:
            raise ValueError(f"Interface language must be one of {sorted(SUPPORTED_INTERFACE_LANGUAGES)}")
        return v

    @field_validator("explanation_language")
    @classmethod
    def _exp_lang(cls, v: str | None) -> str | None:
        if v is not None and v not in SUPPORTED_EXPLANATION_LANGUAGES:
            raise ValueError(f"Explanation language must be one of {sorted(SUPPORTED_EXPLANATION_LANGUAGES)}")
        return v


class OnboardingIn(PreferencesIn):
    native_language: str = Field(max_length=16, pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})?$")
    explanation_language: str = "en"
    prior_arabic: Literal["none", "some_msa", "other_dialect", "some_emirati", "fluent_other"]
    self_reported_level: Literal["new", *LEVEL_ORDER]  # type: ignore[valid-type]
    motivation: Literal[
        "living_in_uae", "work", "study", "travel", "family_friends", "culture", "heritage", "other"
    ]
    script_preference: ScriptPreference
    daily_goal_minutes: Literal[5, 10, 15, 20, 30]


class PlacementIn(StrictModel):
    answers: dict[str, str] = Field(max_length=50)


class AttemptIn(StrictModel):
    exercise_id: int
    response: dict[str, Any]
    hints_used: int = Field(default=0, ge=0, le=10)


class TransliterateIn(StrictModel):
    text: str = Field(min_length=1, max_length=2000)
    direction: Literal["auto", "ar_to_latn", "latn_to_ar"] = "auto"


class AnalyzeIn(StrictModel):
    text: str = Field(min_length=1, max_length=2000)
