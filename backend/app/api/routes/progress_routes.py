from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import DB, CurrentUser
from app.models import Achievement, Exercise, ExerciseAttempt, User, UserAchievement
from app.services import progress
from app.services.grading import tr

router = APIRouter(prefix="/progress", tags=["progress"])


def achievements_payload(
    db: Session, user: User, lang: str, earned_only: bool = False
) -> list[dict[str, Any]]:
    earned = {
        ua.achievement_id: ua.earned_at
        for ua in db.scalars(select(UserAchievement).where(UserAchievement.user_id == user.id))
    }
    out: list[dict[str, Any]] = []
    for a in db.scalars(select(Achievement).order_by(Achievement.position)):
        if earned_only and a.id not in earned:
            continue
        out.append(
            {
                "code": a.code,
                "title": tr(a.title, lang),
                "description": tr(a.description, lang),
                "icon": a.icon,
                "earned": a.id in earned,
                "earned_at": earned[a.id].isoformat() if a.id in earned else None,
            }
        )
    if earned_only:
        out.sort(key=lambda x: str(x["earned_at"] or ""), reverse=True)
    return out


def weaknesses_payload(db: Session, user: User) -> list[dict[str, Any]]:
    from app.ai.tutor import _skill_label

    return [
        {
            "skill": w.skill_tag,
            "label": _skill_label(w.skill_tag),
            "errors": w.error_count,
            "successes": w.success_count,
        }
        for w in progress.top_weaknesses(db, user)
    ]


@router.get("")
def get_progress(db: DB, user: CurrentUser) -> dict:
    stats = progress.summary(db, user)
    db.commit()
    return {"stats": stats, "metrics": progress.metrics(db, user), "weaknesses": weaknesses_payload(db, user)}


@router.get("/achievements")
def get_achievements(db: DB, user: CurrentUser) -> list[dict[str, Any]]:
    progress.check_achievements(db, user)
    db.commit()
    return achievements_payload(db, user, user.preferences.explanation_language)


@router.get("/mistakes")
def recent_mistakes(db: DB, user: CurrentUser, limit: int = 20) -> list[dict[str, Any]]:
    rows = db.execute(
        select(ExerciseAttempt, Exercise)
        .join(Exercise, Exercise.id == ExerciseAttempt.exercise_id)
        .where(ExerciseAttempt.user_id == user.id, ExerciseAttempt.verdict.in_(["incorrect", "partial"]))
        .order_by(ExerciseAttempt.created_at.desc())
        .limit(min(limit, 100))
    ).all()
    lang = user.preferences.explanation_language
    return [
        {
            "exercise_id": ex.id,
            "type": ex.type,
            "instruction": tr(ex.instruction, lang),
            "payload": ex.payload,
            "your_answer": a.response,
            "feedback": a.feedback,
            "at": a.created_at.isoformat(),
        }
        for a, ex in rows
    ]
