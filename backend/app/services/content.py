"""Learner-facing content queries and serialisation.

Answer keys and grading configuration are never included in learner payloads.
Every language item carries its review status so the UI can badge unverified content.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.language.lexicon import visible_statuses as _visible
from app.models import (
    AudioAsset,
    Course,
    Exercise,
    GrammarTopic,
    Lesson,
    LessonProgress,
    Level,
    Unit,
    User,
    UserPreferences,
    VocabularyItem,
)
from app.models.enums import LEVEL_ORDER, ContentStatus, LessonStatus
from app.services import entitlements
from app.services.grading import tr


def visible_statuses() -> list[str]:
    return _visible(get_settings().preview_unreviewed_content)


def is_visible(status: str) -> bool:
    return status in visible_statuses()


def review_label(status: str) -> dict[str, Any]:
    verified = status in (ContentStatus.APPROVED.value, ContentStatus.PUBLISHED.value)
    return {"status": status, "verified": verified}


def audio_info(asset: AudioAsset | None) -> dict[str, Any] | None:
    if asset is None or not is_visible(asset.status) and asset.status != ContentStatus.APPROVED.value:
        return None
    return {
        "id": asset.id,
        "url": f"/api/media/audio/{asset.id}",
        "native_speaker": asset.speaker_is_native_emirati,
        "speaker_label": asset.speaker_label,
    }


def vocab_dict(v: VocabularyItem, lang: str) -> dict[str, Any]:
    return {
        "id": v.id,
        "arabic": v.arabic,
        "transliteration": v.transliteration,
        "transliteration_variants": v.transliteration_variants,
        "arabic_variants": v.arabic_variants,
        "meaning": tr(v.translations, lang),
        "part_of_speech": v.part_of_speech,
        "msa_equivalent": v.msa_equivalent,
        "notes": tr(v.usage_notes, lang),
        "register": v.register,
        "gender_form": v.gender_form,
        "tags": v.tags,
        "audio": audio_info(v.audio),
        "review": review_label(v.status),
    }


def exercise_dict(ex: Exercise, lang: str, db: Session | None = None) -> dict[str, Any]:
    payload = dict(ex.payload)
    audio = audio_info(ex.audio)
    if audio is None and db is not None and payload.get("vocab_id"):
        v = db.get(VocabularyItem, payload["vocab_id"])
        audio = audio_info(v.audio) if v else None
    if audio is not None:
        payload.pop("audio_text", None)  # a real recording exists; don't reveal the text
    return {
        "id": ex.id,
        "type": ex.type,
        "instruction": tr(ex.instruction, lang),
        "payload": payload,
        "hint_count": len(ex.hints.get(lang) or ex.hints.get("en") or []),
        "skill_tags": ex.skill_tags,
        "difficulty": ex.difficulty,
        "points": ex.points,
        "audio": audio,
        "review": review_label(ex.status),
    }


def grammar_dict(g: GrammarTopic, lang: str) -> dict[str, Any]:
    return {
        "id": g.id,
        "slug": g.slug,
        "title": tr(g.title, lang),
        "explanation": tr(g.explanation, lang),
        "examples": g.examples,
        "level": g.level_code,
        "review": review_label(g.status),
    }


def ordered_lessons(db: Session, course: Course) -> list[tuple[Level, Unit, Lesson]]:
    statuses = visible_statuses()
    out = []
    for level in course.levels:
        for unit in level.units:
            if not is_visible(unit.status):
                continue
            for lesson in unit.lessons:
                if lesson.status in statuses:
                    out.append((level, unit, lesson))
    return out


def load_course(db: Session, slug: str) -> Course | None:
    return db.scalar(
        select(Course)
        .where(Course.slug == slug)
        .options(selectinload(Course.levels).selectinload(Level.units).selectinload(Unit.lessons))
    )


def default_course(db: Session) -> Course | None:
    slug = db.scalar(select(Course.slug).order_by(Course.position, Course.id).limit(1))
    return load_course(db, slug) if slug else None


def progress_map(db: Session, user: User) -> dict[int, LessonProgress]:
    return {
        p.lesson_id: p for p in db.scalars(select(LessonProgress).where(LessonProgress.user_id == user.id))
    }


def unlocked_lesson_ids(
    user: User,
    prefs: UserPreferences,
    ordered: list[tuple[Level, Unit, Lesson]],
    progress: dict[int, LessonProgress],
) -> set[int]:
    """Lessons unlock sequentially. Placement unlocks everything below the placed level and its first lesson."""
    if entitlements.is_staff(user):
        return {lesson.id for _, _, lesson in ordered}
    placed = LEVEL_ORDER.index(prefs.placement_level) if prefs.placement_level in LEVEL_ORDER else 0
    unlocked: set[int] = set()
    prev_done = True
    seen_levels: set[str] = set()
    for level, _, lesson in ordered:
        lvl_idx = LEVEL_ORDER.index(level.code) if level.code in LEVEL_ORDER else 0
        first_of_level = level.code not in seen_levels
        seen_levels.add(level.code)
        if prev_done or lvl_idx < placed or (first_of_level and lvl_idx == placed):
            unlocked.add(lesson.id)
        p = progress.get(lesson.id)
        prev_done = bool(p and p.status == LessonStatus.COMPLETED.value)
    return unlocked


def course_path(db: Session, user: User, course: Course, lang: str) -> dict[str, Any]:
    prefs = user.preferences
    plan = entitlements.current_plan(db, user)
    ordered = ordered_lessons(db, course)
    progress = progress_map(db, user)
    unlocked = unlocked_lesson_ids(user, prefs, ordered, progress)
    next_lesson_id = None
    levels_out = []
    for level in course.levels:
        units_out: list[dict[str, Any]] = []
        for unit in level.units:
            if not is_visible(unit.status):
                continue
            lessons_out: list[dict[str, Any]] = []
            for lesson in unit.lessons:
                if not is_visible(lesson.status):
                    continue
                p = progress.get(lesson.id)
                status = p.status if p else LessonStatus.NOT_STARTED.value
                accessible = entitlements.can_access_lesson(db, user, lesson, plan)
                is_unlocked = lesson.id in unlocked
                if (
                    next_lesson_id is None
                    and is_unlocked
                    and accessible
                    and status != LessonStatus.COMPLETED.value
                ):
                    next_lesson_id = lesson.id
                lessons_out.append(
                    {
                        "id": lesson.id,
                        "slug": lesson.slug,
                        "title": tr(lesson.title, lang),
                        "description": tr(lesson.description, lang),
                        "estimated_minutes": lesson.estimated_minutes,
                        "xp_reward": lesson.xp_reward,
                        "difficulty": lesson.difficulty,
                        "status": status,
                        "best_score": p.best_score if p else 0,
                        "unlocked": is_unlocked,
                        "requires_premium": not accessible,
                        "review": review_label(lesson.status),
                    }
                )
            units_out.append(
                {
                    "id": unit.id,
                    "slug": unit.slug,
                    "title": tr(unit.title, lang),
                    "description": tr(unit.description, lang),
                    "lessons": lessons_out,
                }
            )
        total = sum(len(u["lessons"]) for u in units_out)
        done = sum(1 for u in units_out for lesson_out in u["lessons"] if lesson_out["status"] == "completed")
        levels_out.append(
            {
                "id": level.id,
                "code": level.code,
                "title": tr(level.title, lang),
                "description": tr(level.description, lang),
                "outcomes": level.outcomes.get(lang) or level.outcomes.get("en", []),
                "cefr_inspired": level.cefr_inspired,
                "units": units_out,
                "lesson_count": total,
                "completed_count": done,
                "in_development": total == 0,
            }
        )
    return {
        "course": {
            "id": course.id,
            "slug": course.slug,
            "title": tr(course.title, lang),
            "description": tr(course.description, lang),
        },
        "plan": plan,
        "levels": levels_out,
        "next_lesson_id": next_lesson_id,
        "preview_unreviewed_content": get_settings().preview_unreviewed_content,
    }


def current_level_code(db: Session, user: User, course: Course) -> str:
    """The level of the learner's next lesson, else their placement level, else beginner."""
    path = course_path(db, user, course, "en")
    for level in path["levels"]:
        for unit in level["units"]:
            for lesson in unit["lessons"]:
                if lesson["id"] == path["next_lesson_id"]:
                    return str(level["code"])
    return user.preferences.placement_level or LEVEL_ORDER[0]
