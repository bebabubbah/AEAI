from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import DB, CurrentUser
from app.core.config import get_settings
from app.language.lexicon import get_lexicon
from app.models import Exercise, ExerciseAttempt, Lesson, LessonProgress, LessonSession, ReviewItem, User
from app.models.enums import LessonStatus
from app.schemas.common import AttemptIn
from app.services import entitlements, progress
from app.services.content import (
    course_path,
    default_course,
    exercise_dict,
    grammar_dict,
    is_visible,
    load_course,
    ordered_lessons,
    progress_map,
    review_label,
    unlocked_lesson_ids,
    visible_statuses,
    vocab_dict,
)
from app.services.grading import GradingError, grade, tr

router = APIRouter(tags=["learn"])

REVIEW_SESSION_SIZE = 10
REVIEW_XP_PER_CORRECT = 3


def _lang(user: User) -> str:
    return user.preferences.explanation_language or "en"


@router.get("/courses")
def list_courses(db: DB, user: CurrentUser) -> list[dict[str, Any]]:
    course = default_course(db)
    return [course_path(db, user, course, _lang(user))["course"]] if course else []


@router.get("/courses/{slug}/path")
def get_course_path(slug: str, db: DB, user: CurrentUser) -> dict:
    course = load_course(db, slug)
    if course is None:
        raise HTTPException(404, "Course not found")
    return course_path(db, user, course, _lang(user))


def _lesson_access(db: DB, user: User, lesson: Lesson) -> dict[str, bool]:
    course = lesson.unit.level.course
    ordered = ordered_lessons(db, load_course(db, course.slug))  # type: ignore[arg-type]
    unlocked = lesson.id in unlocked_lesson_ids(user, user.preferences, ordered, progress_map(db, user))
    return {"unlocked": unlocked, "accessible": entitlements.can_access_lesson(db, user, lesson)}


def _get_visible_lesson(db: DB, lesson_id: int) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or not is_visible(lesson.status):
        raise HTTPException(404, "Lesson not found")
    return lesson


@router.get("/lessons/{lesson_id}")
def get_lesson(lesson_id: int, db: DB, user: CurrentUser) -> dict:
    lesson = _get_visible_lesson(db, lesson_id)
    lang = _lang(user)
    access = _lesson_access(db, user, lesson)
    p = db.scalar(
        select(LessonProgress).where(LessonProgress.user_id == user.id, LessonProgress.lesson_id == lesson.id)
    )
    statuses = visible_statuses()
    return {
        "id": lesson.id,
        "slug": lesson.slug,
        "title": tr(lesson.title, lang),
        "description": tr(lesson.description, lang),
        "objectives": lesson.objectives.get(lang) or lesson.objectives.get("en", []),
        "notes": tr(lesson.notes, lang),
        "difficulty": lesson.difficulty,
        "estimated_minutes": lesson.estimated_minutes,
        "xp_reward": lesson.xp_reward,
        "level": {"code": lesson.unit.level.code, "title": tr(lesson.unit.level.title, lang)},
        "unit": {"slug": lesson.unit.slug, "title": tr(lesson.unit.title, lang)},
        "vocabulary": [vocab_dict(v, lang) for v in lesson.vocabulary if v.status in statuses],
        "examples": [
            {
                "id": e.id,
                "arabic": e.arabic,
                "transliteration": e.transliteration,
                "translation": tr(e.translations, lang),
                "speaker": e.speaker,
                "notes": tr(e.notes, lang),
                "audio": None
                if e.audio is None
                else {
                    "id": e.audio.id,
                    "url": f"/api/media/audio/{e.audio.id}",
                    "native_speaker": e.audio.speaker_is_native_emirati,
                },
                "review": review_label(e.status),
            }
            for e in lesson.examples
            if e.status in statuses
        ],
        "grammar": [grammar_dict(g, lang) for g in lesson.grammar_topics if g.status in statuses],
        "exercise_count": sum(1 for e in lesson.exercises if e.status in statuses),
        "progress": {
            "status": p.status if p else LessonStatus.NOT_STARTED.value,
            "best_score": p.best_score if p else 0,
            "completions": p.completions if p else 0,
        },
        "unlocked": access["unlocked"],
        "requires_premium": not access["accessible"],
        "review": review_label(lesson.status),
    }


@router.post("/lessons/{lesson_id}/sessions", status_code=201)
def start_lesson(lesson_id: int, db: DB, user: CurrentUser) -> dict:
    lesson = _get_visible_lesson(db, lesson_id)
    access = _lesson_access(db, user, lesson)
    if not access["accessible"]:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "This lesson is part of Al Ramsa Premium.")
    if not access["unlocked"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Complete the previous lesson to unlock this one.")
    statuses = visible_statuses()
    exercises = [e for e in lesson.exercises if e.status in statuses]
    if not exercises:
        raise HTTPException(409, "This lesson has no exercises yet.")
    session = LessonSession(
        user_id=user.id, lesson_id=lesson.id, kind="lesson", exercise_ids=[e.id for e in exercises]
    )
    db.add(session)
    p = db.scalar(
        select(LessonProgress).where(LessonProgress.user_id == user.id, LessonProgress.lesson_id == lesson.id)
    )
    if p is None:
        p = LessonProgress(user_id=user.id, lesson_id=lesson.id, status=LessonStatus.IN_PROGRESS.value)
        db.add(p)
    elif p.status == LessonStatus.NOT_STARTED.value:
        p.status = LessonStatus.IN_PROGRESS.value
    p.last_activity_at = datetime.now(UTC)
    db.commit()
    lang = _lang(user)
    return {
        "session_id": str(session.id),
        "kind": "lesson",
        "lesson_id": lesson.id,
        "title": tr(lesson.title, lang),
        "exercises": [exercise_dict(e, lang, db) for e in exercises],
    }


def _get_session(db: DB, user: User, session_id: uuid.UUID) -> LessonSession:
    session = db.get(LessonSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(404, "Session not found")
    return session


@router.get("/exercises/{exercise_id}/hints/{n}")
def get_hint(exercise_id: int, n: int, db: DB, user: CurrentUser) -> dict:
    ex = db.get(Exercise, exercise_id)
    if ex is None or not is_visible(ex.status):
        raise HTTPException(404, "Exercise not found")
    hints = ex.hints.get(_lang(user)) or ex.hints.get("en") or []
    if n < 0 or n >= len(hints):
        raise HTTPException(404, "No more hints")
    return {"hint": hints[n], "index": n, "remaining": len(hints) - n - 1}


@router.post("/sessions/{session_id}/attempts")
def submit_attempt(session_id: uuid.UUID, body: AttemptIn, db: DB, user: CurrentUser) -> dict:
    session = _get_session(db, user, session_id)
    if session.completed_at is not None:
        raise HTTPException(409, "This session is already complete.")
    if body.exercise_id not in session.exercise_ids:
        raise HTTPException(400, "Exercise is not part of this session.")
    ex = db.get(Exercise, body.exercise_id)
    if ex is None:
        raise HTTPException(404, "Exercise not found")
    lexicon = get_lexicon(db, get_settings().preview_unreviewed_content)
    try:
        result = grade(ex, body.response, lexicon, _lang(user))
    except GradingError as exc:
        raise HTTPException(422, str(exc)) from exc
    first = (
        db.scalar(
            select(ExerciseAttempt.id)
            .where(ExerciseAttempt.session_id == session.id, ExerciseAttempt.exercise_id == ex.id)
            .limit(1)
        )
        is None
    )
    db.add(
        ExerciseAttempt(
            user_id=user.id,
            exercise_id=ex.id,
            session_id=session.id,
            response=body.response,
            verdict=result.verdict.value,
            score=result.score,
            hints_used=body.hints_used,
            is_first_attempt=first,
            feedback=result.as_dict(),
        )
    )
    xp = 0
    if first:
        progress.record_skill_outcome(db, user, ex.skill_tags, result.passed)
        progress.schedule_review(db, user, ex.id, result.passed)
        if result.passed:
            xp = (
                max(3, ex.points - 3 * body.hints_used) if session.kind == "lesson" else REVIEW_XP_PER_CORRECT
            )
    if xp:
        progress.award_xp(db, user, xp, "exercise", str(ex.id))
        session.xp_earned += xp
    db.commit()
    return {**result.as_dict(), "xp": xp, "first_attempt": first}


@router.post("/sessions/{session_id}/complete")
def complete_session(session_id: uuid.UUID, db: DB, user: CurrentUser) -> dict:
    session = _get_session(db, user, session_id)
    if session.completed_at is not None:
        raise HTTPException(409, "This session is already complete.")
    attempts = db.scalars(
        select(ExerciseAttempt).where(ExerciseAttempt.session_id == session.id).order_by(ExerciseAttempt.id)
    ).all()
    first_scores: dict[int, ExerciseAttempt] = {}
    for a in attempts:
        first_scores.setdefault(a.exercise_id, a)
    missing = [eid for eid in session.exercise_ids if eid not in first_scores]
    if missing:
        raise HTTPException(409, f"{len(missing)} exercise(s) still to answer.")
    score = sum(first_scores[eid].score for eid in session.exercise_ids) / len(session.exercise_ids)
    session.completed_at = datetime.now(UTC)
    session.score = round(score, 4)
    lang = _lang(user)
    bonus = 0
    lesson_title = None
    if session.kind == "lesson" and session.lesson_id is not None:
        lesson = db.get(Lesson, session.lesson_id)
        assert lesson is not None
        lesson_title = tr(lesson.title, lang)
        p = db.scalar(
            select(LessonProgress).where(
                LessonProgress.user_id == user.id, LessonProgress.lesson_id == lesson.id
            )
        )
        if p is None:
            p = LessonProgress(user_id=user.id, lesson_id=lesson.id)
            db.add(p)
        first_completion = p.status != LessonStatus.COMPLETED.value
        p.status = LessonStatus.COMPLETED.value
        p.completions = (p.completions or 0) + 1
        p.best_score = max(p.best_score or 0, score)
        p.completed_at = p.completed_at or datetime.now(UTC)
        p.last_activity_at = datetime.now(UTC)
        bonus = lesson.xp_reward if first_completion else max(5, lesson.xp_reward // 4)
        if score >= 0.999:
            bonus += 5
        progress.award_xp(db, user, bonus, "lesson", str(lesson.id))
        session.xp_earned += bonus
    db.flush()
    new_achievements = progress.check_achievements(db, user)
    stats = progress.summary(db, user)
    db.commit()
    mistakes = []
    for eid in session.exercise_ids:
        a = first_scores[eid]
        if a.verdict in ("incorrect", "partial"):
            ex = db.get(Exercise, eid)
            mistakes.append(
                {
                    "exercise": exercise_dict(ex, lang, db) if ex else None,
                    "your_answer": a.response,
                    "feedback": a.feedback,
                }
            )
    return {
        "session_id": str(session.id),
        "kind": session.kind,
        "lesson_title": lesson_title,
        "score": session.score,
        "xp_earned": session.xp_earned,
        "completion_bonus": bonus,
        "mistakes": mistakes,
        "new_achievements": [
            {
                "code": a.code,
                "title": tr(a.title, lang),
                "description": tr(a.description, lang),
                "icon": a.icon,
            }
            for a in new_achievements
        ],
        "stats": stats,
    }


@router.get("/review/summary")
def review_summary(db: DB, user: CurrentUser) -> dict:
    now = datetime.now(UTC)
    items = db.scalars(select(ReviewItem).where(ReviewItem.user_id == user.id)).all()
    due = [
        i
        for i in items
        if (i.due_at if i.due_at.tzinfo else i.due_at.replace(tzinfo=UTC)) <= now and i.box < 5
    ]
    return {
        "due": len(due),
        "total_in_queue": len([i for i in items if i.box < 5]),
        "mastered": len([i for i in items if i.box >= 5]),
        "next_due_at": min((i.due_at for i in items if i.box < 5), default=None),
    }


@router.post("/review/sessions", status_code=201)
def start_review(db: DB, user: CurrentUser) -> dict:
    now = datetime.now(UTC)
    statuses = visible_statuses()
    due = db.scalars(
        select(ReviewItem)
        .where(ReviewItem.user_id == user.id, ReviewItem.due_at <= now, ReviewItem.box < 5)
        .order_by(ReviewItem.due_at)
        .limit(REVIEW_SESSION_SIZE * 2)
    ).all()
    exercises = []
    for item in due:
        ex = db.get(Exercise, item.exercise_id)
        if ex and ex.status in statuses:
            exercises.append(ex)
        if len(exercises) >= REVIEW_SESSION_SIZE:
            break
    if not exercises:
        raise HTTPException(409, "Nothing is due for review right now. Great work!")
    session = LessonSession(
        user_id=user.id, lesson_id=None, kind="review", exercise_ids=[e.id for e in exercises]
    )
    db.add(session)
    db.commit()
    lang = _lang(user)
    return {
        "session_id": str(session.id),
        "kind": "review",
        "lesson_id": None,
        "title": "Review",
        "exercises": [exercise_dict(e, lang, db) for e in exercises],
    }


@router.post("/review/sessions/{session_id}/attempts")
def submit_review_attempt(session_id: uuid.UUID, body: AttemptIn, db: DB, user: CurrentUser) -> dict:
    """Review attempts always update the Leitner schedule (handled in submit_attempt on first attempt)."""
    return submit_attempt(session_id, body, db, user)
