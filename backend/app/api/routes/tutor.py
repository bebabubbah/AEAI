from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import Field
from sqlalchemy import select

from app.ai.providers import get_provider
from app.ai.tutor import BASELINE_PROVIDER, TutorContext, respond, start_conversation
from app.api.deps import DB, CurrentUser
from app.core.config import get_settings
from app.language.lexicon import get_lexicon
from app.models import RoleplayScenario, TutorConversation, TutorMessage, User
from app.models.enums import Plan, TutorMode
from app.schemas.common import StrictModel
from app.services import entitlements, progress
from app.services.content import current_level_code, default_course, visible_statuses
from app.services.grading import tr

router = APIRouter(prefix="/tutor", tags=["tutor"])

MODE_INFO = {
    TutorMode.CONVERSATION.value: (
        "Conversation partner",
        "Guided everyday conversations that adapt to your level.",
    ),
    TutorMode.TEACHER.value: ("Teacher", "Ask about vocabulary, grammar, pronunciation and Emirati vs MSA."),
    TutorMode.WRITING_EXAMINER.value: (
        "Writing examiner",
        "Get word-by-word corrections that separate real mistakes from spelling variants.",
    ),
    TutorMode.ROLEPLAY.value: (
        "Roleplay",
        "Practise real situations: cafés, taxis, the souq, a majlis and more.",
    ),
    TutorMode.REVISION_COACH.value: ("Revision coach", "Personalised practice built from your own mistakes."),
}


class NewConversationIn(StrictModel):
    mode: TutorMode
    scenario_id: int | None = None


class MessageIn(StrictModel):
    text: str = Field(default="", max_length=2000)
    response: dict[str, Any] | None = None
    action: Literal["hint", "skip"] | None = None


def _ctx(db: DB, user: User, conv: TutorConversation) -> TutorContext:
    course = default_course(db)
    level = current_level_code(db, user, course) if course else "beginner"
    return TutorContext(
        db=db,
        user=user,
        lexicon=get_lexicon(db, get_settings().preview_unreviewed_content),
        lang=user.preferences.explanation_language or "en",
        level=level,
        conversation=conv,
    )


def _msg(m: TutorMessage) -> dict[str, Any]:
    return {
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "data": m.data,
        "created_at": m.created_at.isoformat(),
    }


def _conv(c: TutorConversation, with_messages: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": str(c.id),
        "mode": c.mode,
        "title": c.title,
        "scenario_id": c.scenario_id,
        "state": c.state,
        "created_at": c.created_at.isoformat(),
        "updated_at": (c.updated_at or c.created_at).isoformat(),
        "completed": c.completed_at is not None,
    }
    if with_messages:
        out["messages"] = [_msg(m) for m in c.messages]
    return out


def _usage(db: DB, user: User) -> dict[str, Any]:
    plan = entitlements.current_plan(db, user)
    return {
        "used_today": entitlements.tutor_messages_today(db, user),
        "daily_limit": entitlements.tutor_daily_limit(db, user, plan),
        "plan": plan,
    }


@router.get("/status")
def tutor_status(db: DB, user: CurrentUser) -> dict[str, Any]:
    provider = get_provider()
    available = provider.is_available()
    info: dict[str, Any] = {
        "engine": BASELINE_PROVIDER,
        "engine_description": "The app's own curriculum-grounded tutor: lexicon lookup, rule-based analysis and scripted "
        "scenarios. Works without any language model.",
        "llm_enrichment": available,
        "modes": [
            {"mode": k, "title": v[0], "description": v[1], "premium": k == TutorMode.REVISION_COACH.value}
            for k, v in MODE_INFO.items()
        ],
        "usage": _usage(db, user),
    }
    if entitlements.is_staff(user):
        info["provider"] = {
            "name": provider.name,
            "model": provider.model or None,
            "available": available,
            "note": "Third-party open-weight model used for local inference only; not trained for this app."
            if provider.name != "none"
            else None,
        }
    return info


@router.get("/scenarios")
def list_scenarios(db: DB, user: CurrentUser, mode: str | None = None) -> list[dict[str, Any]]:
    lang = user.preferences.explanation_language
    stmt = (
        select(RoleplayScenario)
        .where(RoleplayScenario.status.in_(visible_statuses()))
        .order_by(RoleplayScenario.position)
    )
    if mode:
        stmt = stmt.where(RoleplayScenario.mode == mode)
    return [
        {
            "id": s.id,
            "slug": s.slug,
            "mode": s.mode,
            "title": tr(s.title, lang),
            "setting": tr(s.setting, lang),
            "goal": tr(s.learner_goal, lang),
            "level": s.level_code,
            "steps": len(s.steps),
            "verified": s.status in ("approved", "published"),
        }
        for s in db.scalars(stmt)
    ]


@router.get("/conversations")
def list_conversations(db: DB, user: CurrentUser) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(TutorConversation)
        .where(TutorConversation.user_id == user.id)
        .order_by(TutorConversation.updated_at.desc())
        .limit(50)
    )
    return [_conv(c) for c in rows]


def _get_conv(db: DB, user: User, conv_id: uuid.UUID) -> TutorConversation:
    conv = db.get(TutorConversation, conv_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    return conv


@router.post("/conversations", status_code=201)
def create_conversation(body: NewConversationIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    mode = body.mode.value
    plan = entitlements.current_plan(db, user)
    if mode == TutorMode.REVISION_COACH.value and plan == Plan.FREE.value and not entitlements.is_staff(user):
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED, "The revision coach is part of Al Ramsa Premium."
        )
    scenario = None
    if mode in (TutorMode.ROLEPLAY.value, TutorMode.CONVERSATION.value) and body.scenario_id is not None:
        scenario = db.get(RoleplayScenario, body.scenario_id)
        if scenario is None or scenario.status not in visible_statuses():
            raise HTTPException(404, "Scenario not found")
    if mode == TutorMode.ROLEPLAY.value and scenario is None:
        raise HTTPException(422, "Choose a roleplay scenario.")
    lang = user.preferences.explanation_language
    title = tr(scenario.title, lang) if scenario else MODE_INFO[mode][0]
    conv = TutorConversation(
        user_id=user.id, mode=mode, scenario_id=scenario.id if scenario else None, title=title, state={}
    )
    db.add(conv)
    db.flush()
    reply = start_conversation(_ctx(db, user, conv), scenario)
    db.add(TutorMessage(conversation_id=conv.id, role="tutor", content=reply.summary(), data=reply.data()))
    db.commit()
    db.refresh(conv)
    return _conv(conv, with_messages=True)


@router.get("/conversations/{conv_id}")
def get_conversation(conv_id: uuid.UUID, db: DB, user: CurrentUser) -> dict[str, Any]:
    return _conv(_get_conv(db, user, conv_id), with_messages=True)


@router.delete("/conversations/{conv_id}", status_code=204)
def delete_conversation(conv_id: uuid.UUID, db: DB, user: CurrentUser) -> None:
    db.delete(_get_conv(db, user, conv_id))
    db.commit()


@router.post("/conversations/{conv_id}/messages")
def send_message(conv_id: uuid.UUID, body: MessageIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    conv = _get_conv(db, user, conv_id)
    if not body.text.strip() and body.response is None and body.action is None:
        raise HTTPException(422, "Message is empty.")
    usage = _usage(db, user)
    if usage["used_today"] >= usage["daily_limit"]:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"You've reached today's limit of {usage['daily_limit']} tutor messages on the "
            f"{usage['plan']} plan. Your limit resets tomorrow (UTC).",
        )
    shown = body.text.strip() or (
        "[hint]" if body.action == "hint" else "[skip]" if body.action == "skip" else "[answer]"
    )
    user_msg = TutorMessage(
        conversation_id=conv.id,
        role="user",
        content=shown,
        data={"response": body.response, "action": body.action} if body.response or body.action else {},
    )
    db.add(user_msg)
    db.flush()
    db.refresh(conv)
    reply = respond(_ctx(db, user, conv), body.text.strip(), body.response, body.action)
    tutor_msg = TutorMessage(
        conversation_id=conv.id, role="tutor", content=reply.summary(), data=reply.data()
    )
    db.add(tutor_msg)
    from datetime import UTC, datetime

    conv.updated_at = datetime.now(UTC)
    if conv.state is not None:
        conv.state = dict(conv.state)  # mark JSON as modified
    db.flush()
    new_achievements = progress.check_achievements(db, user)
    db.commit()
    lang = user.preferences.explanation_language
    return {
        "user_message": _msg(user_msg),
        "tutor_message": _msg(tutor_msg),
        "conversation": _conv(conv),
        "usage": _usage(db, user),
        "new_achievements": [{"code": a.code, "title": tr(a.title, lang)} for a in new_achievements],
    }
