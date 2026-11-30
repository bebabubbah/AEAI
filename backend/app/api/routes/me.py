from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status

from app.api.deps import DB, CurrentUser
from app.api.serializers import me_payload
from app.content.loader import load_placement
from app.models.enums import LEVEL_ORDER
from app.schemas.common import OnboardingIn, PlacementIn, PreferencesIn, ProfileIn
from app.services import progress
from app.services.content import course_path, current_level_code, default_course

router = APIRouter(prefix="/me", tags=["me"])


@router.patch("/profile")
def update_profile(body: ProfileIn, db: DB, user: CurrentUser) -> dict:
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user.profile, field, value)
    db.commit()
    return me_payload(db, user)


@router.patch("/preferences")
def update_preferences(body: PreferencesIn, db: DB, user: CurrentUser) -> dict:
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user.preferences, field, value.value if hasattr(value, "value") else value)
    db.commit()
    return me_payload(db, user)


@router.post("/onboarding")
def complete_onboarding(body: OnboardingIn, db: DB, user: CurrentUser) -> dict:
    prefs = user.preferences
    for field, value in body.model_dump().items():
        if value is not None:
            setattr(prefs, field, value.value if hasattr(value, "value") else value)
    # Learners who are new or have no Emirati background start at Beginner; placement can raise this.
    if body.self_reported_level == "new" or body.prior_arabic == "none":
        prefs.placement_level = "beginner"
    prefs.onboarding_completed = True
    db.commit()
    return me_payload(db, user)


@router.get("/placement")
def placement_questions(_user: CurrentUser) -> dict:
    data = load_placement()
    return {
        "questions": [{k: q[k] for k in ("id", "level", "question", "options")} for q in data["questions"]]
    }


@router.post("/placement")
def submit_placement(body: PlacementIn, db: DB, user: CurrentUser) -> dict:
    data = load_placement()
    by_level: dict[str, list[bool]] = {}
    for q in data["questions"]:
        by_level.setdefault(q["level"], []).append(body.answers.get(q["id"]) == q["answer"])
    score = sum(sum(v) for v in by_level.values())

    def passed(level: str, ratio: float) -> bool:
        results = by_level.get(level, [])
        return bool(results) and sum(results) / len(results) >= ratio

    placed = "beginner"
    if passed("beginner", 0.75) and passed("elementary", 0.66):
        placed = "elementary"
        if passed("intermediate", 0.66):
            placed = "intermediate"
    user.preferences.placement_level = placed
    user.preferences.placement_score = score
    db.commit()
    return {
        "placement_level": placed,
        "score": score,
        "total": len(data["questions"]),
        "by_level": {k: {"correct": sum(v), "total": len(v)} for k, v in by_level.items()},
        "note": "Placement is a guide, not a certification. You can revisit earlier lessons at any time.",
    }


@router.get("/dashboard")
def dashboard(db: DB, user: CurrentUser) -> dict[str, Any]:
    lang = user.preferences.explanation_language
    stats = progress.summary(db, user)
    new_achievements = progress.check_achievements(db, user)
    db.commit()
    course = default_course(db)
    path = course_path(db, user, course, lang) if course else None
    next_lesson = None
    current_unit = None
    if path and path["next_lesson_id"]:
        for level in path["levels"]:
            for unit in level["units"]:
                for lesson in unit["lessons"]:
                    if lesson["id"] == path["next_lesson_id"]:
                        next_lesson = {**lesson, "level": level["title"], "unit": unit["title"]}
                        current_unit = {
                            "title": unit["title"],
                            "total": len(unit["lessons"]),
                            "completed": sum(1 for x in unit["lessons"] if x["status"] == "completed"),
                        }
    level_code = current_level_code(db, user, course) if course else LEVEL_ORDER[0]
    level_info = next((lv for lv in (path or {}).get("levels", []) if lv["code"] == level_code), None)
    from app.api.routes.progress_routes import achievements_payload, weaknesses_payload

    return {
        "display_name": user.profile.display_name,
        "stats": stats,
        "current_level": {
            "code": level_code,
            "title": level_info["title"] if level_info else level_code.title(),
            "completed": level_info["completed_count"] if level_info else 0,
            "total": level_info["lesson_count"] if level_info else 0,
        },
        "next_lesson": next_lesson,
        "current_unit": current_unit,
        "course_completed_lessons": sum(lv["completed_count"] for lv in (path or {}).get("levels", [])),
        "course_total_lessons": sum(lv["lesson_count"] for lv in (path or {}).get("levels", [])),
        "recent_achievements": achievements_payload(db, user, lang, earned_only=True)[:3],
        "new_achievements": [a.code for a in new_achievements],
        "weaknesses": weaknesses_payload(db, user)[:3],
    }


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(db: DB, user: CurrentUser) -> None:
    if user.role == "admin":
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Administrators must be demoted before deleting their account."
        )
    db.delete(user)
    db.commit()
