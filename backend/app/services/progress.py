"""Progress, XP, streaks, achievements, spaced review and weakness tracking.

Everything shown to learners is derived from recorded activity (the XP ledger,
attempts and lesson progress). Nothing is hard-coded.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Achievement,
    ExerciseAttempt,
    LessonProgress,
    LessonSession,
    ReviewItem,
    Streak,
    TutorConversation,
    TutorMessage,
    User,
    UserAchievement,
    UserWeakness,
    XpEvent,
)
from app.models.enums import LessonStatus, Verdict

STREAK_MIN_XP = 10  # XP needed on a day for it to count towards the streak
XP_PER_GOAL_MINUTE = 4
LEITNER_DAYS = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16}


def tz_for(user: User) -> ZoneInfo:
    try:
        return ZoneInfo(user.profile.timezone or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def local_today(user: User) -> date:
    return datetime.now(tz_for(user)).date()


def daily_goal_xp(user: User) -> int:
    return max(10, user.preferences.daily_goal_minutes * XP_PER_GOAL_MINUTE)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def xp_by_local_day(db: Session, user: User, days: int = 400) -> dict[date, int]:
    since = datetime.now(UTC) - timedelta(days=days)
    tz = tz_for(user)
    totals: dict[date, int] = defaultdict(int)
    rows = db.execute(
        select(XpEvent.amount, XpEvent.created_at).where(
            XpEvent.user_id == user.id, XpEvent.created_at >= since
        )
    )
    for amount, created in rows:
        totals[_aware(created).astimezone(tz).date()] += amount
    return totals


def recompute_streak(db: Session, user: User) -> Streak:
    streak = db.get(Streak, user.id) or Streak(user_id=user.id)
    db.add(streak)
    days = {d for d, xp in xp_by_local_day(db, user).items() if xp >= STREAK_MIN_XP}
    today = local_today(user)
    cursor = today if today in days else today - timedelta(days=1)
    current = 0
    while cursor in days:
        current += 1
        cursor -= timedelta(days=1)
    longest, run, prev = 0, 0, None
    for d in sorted(days):
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        longest = max(longest, run)
        prev = d
    streak.current_streak = current
    streak.longest_streak = max(longest, streak.longest_streak or 0)
    streak.last_active_date = max(days) if days else None
    return streak


def award_xp(db: Session, user: User, amount: int, source: str, ref: str | None = None) -> int:
    if amount <= 0:
        return 0
    db.add(XpEvent(user_id=user.id, amount=amount, source=source, source_ref=ref))
    db.flush()
    recompute_streak(db, user)
    return amount


def total_xp(db: Session, user: User) -> int:
    return int(
        db.scalar(select(func.coalesce(func.sum(XpEvent.amount), 0)).where(XpEvent.user_id == user.id)) or 0
    )


# ---------------------------------------------------------------- attempts → weakness/review


def record_skill_outcome(db: Session, user: User, skills: list[str], passed: bool) -> None:
    now = datetime.now(UTC)
    for tag in {s for s in skills if s}:
        w = db.scalar(
            select(UserWeakness).where(UserWeakness.user_id == user.id, UserWeakness.skill_tag == tag)
        )
        if w is None:
            w = UserWeakness(user_id=user.id, skill_tag=tag, error_count=0, success_count=0)
            db.add(w)
        if passed:
            w.success_count += 1
        else:
            w.error_count += 1
            w.last_error_at = now


def schedule_review(db: Session, user: User, exercise_id: int, passed: bool) -> None:
    """Leitner scheduling: wrong answers enter (or return to) box 1; right answers move up."""
    item = db.scalar(
        select(ReviewItem).where(ReviewItem.user_id == user.id, ReviewItem.exercise_id == exercise_id)
    )
    now = datetime.now(UTC)
    if item is None:
        if passed:
            return  # only exercises the learner struggled with enter the review queue
        db.add(
            ReviewItem(
                user_id=user.id, exercise_id=exercise_id, box=1, due_at=now + timedelta(hours=4), lapses=1
            )
        )
        return
    if passed:
        item.box = min(5, item.box + 1)
    else:
        item.box = 1
        item.lapses += 1
    item.due_at = now + timedelta(days=LEITNER_DAYS[item.box]) if passed else now + timedelta(hours=4)
    item.last_reviewed_at = now


def due_review_count(db: Session, user: User) -> int:
    return int(
        db.scalar(
            select(func.count(ReviewItem.id)).where(
                ReviewItem.user_id == user.id, ReviewItem.due_at <= datetime.now(UTC), ReviewItem.box < 5
            )
        )
        or 0
    )


def top_weaknesses(db: Session, user: User, limit: int = 5) -> list[UserWeakness]:
    rows = db.scalars(
        select(UserWeakness).where(UserWeakness.user_id == user.id, UserWeakness.error_count > 0)
    ).all()
    # Rank by error rate weighted by volume; ignore skills mastered since (success >> error).
    scored = sorted(
        rows,
        key=lambda w: (
            -(w.error_count / (w.error_count + w.success_count)) * min(1.0, (w.error_count + 1) / 3)
        ),
    )
    return [w for w in scored if w.error_count >= max(1, w.success_count // 3)][:limit]


# ---------------------------------------------------------------- achievements


def metrics(db: Session, user: User) -> dict[str, int]:
    lessons_completed = db.scalar(
        select(func.count(LessonProgress.id)).where(
            LessonProgress.user_id == user.id, LessonProgress.status == LessonStatus.COMPLETED.value
        )
    )
    perfect = db.scalar(
        select(func.count(LessonSession.id)).where(
            LessonSession.user_id == user.id, LessonSession.kind == "lesson", LessonSession.score >= 0.999
        )
    )
    streak = db.get(Streak, user.id)
    tutor_msgs = db.scalar(
        select(func.count(TutorMessage.id))
        .join(TutorConversation, TutorConversation.id == TutorMessage.conversation_id)
        .where(TutorConversation.user_id == user.id, TutorMessage.role == "user")
    )
    roleplays = db.scalar(
        select(func.count(TutorConversation.id)).where(
            TutorConversation.user_id == user.id,
            TutorConversation.mode.in_(["roleplay", "conversation"]),
            TutorConversation.completed_at.is_not(None),
        )
    )
    from app.models import Exercise

    writing = db.scalar(
        select(func.count(ExerciseAttempt.id))
        .join(Exercise, Exercise.id == ExerciseAttempt.exercise_id)
        .where(ExerciseAttempt.user_id == user.id, Exercise.type.in_(["writing", "conversation_response"]))
    )
    review_correct = db.scalar(
        select(func.count(ExerciseAttempt.id))
        .join(LessonSession, LessonSession.id == ExerciseAttempt.session_id)
        .where(
            ExerciseAttempt.user_id == user.id,
            LessonSession.kind == "review",
            ExerciseAttempt.verdict.in_(
                [Verdict.CORRECT.value, Verdict.ACCEPTED_VARIANT.value, Verdict.SPELLING_VARIANT.value]
            ),
        )
    )
    return {
        "lessons_completed": int(lessons_completed or 0),
        "perfect_lessons": int(perfect or 0),
        "streak": max(streak.current_streak, streak.longest_streak) if streak else 0,
        "total_xp": total_xp(db, user),
        "tutor_messages": int(tutor_msgs or 0),
        "roleplays_completed": int(roleplays or 0),
        "writing_submissions": int(writing or 0),
        "review_correct": int(review_correct or 0),
    }


def check_achievements(db: Session, user: User) -> list[Achievement]:
    earned_ids = set(
        db.scalars(select(UserAchievement.achievement_id).where(UserAchievement.user_id == user.id))
    )
    pending = [
        a for a in db.scalars(select(Achievement).order_by(Achievement.position)) if a.id not in earned_ids
    ]
    if not pending:
        return []
    m = metrics(db, user)
    newly: list[Achievement] = []
    for a in pending:
        metric, threshold = a.criteria.get("metric"), int(a.criteria.get("threshold", 1))
        if metric in m and m[metric] >= threshold:
            db.add(UserAchievement(user_id=user.id, achievement_id=a.id))
            newly.append(a)
    if newly:
        db.flush()
    return newly


# ---------------------------------------------------------------- summary


def summary(db: Session, user: User) -> dict[str, Any]:
    by_day = xp_by_local_day(db, user, days=14)
    today = local_today(user)
    week = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        week.append({"date": d.isoformat(), "weekday": d.strftime("%a"), "xp": by_day.get(d, 0)})
    streak = recompute_streak(db, user)
    attempts = db.execute(
        select(func.count(ExerciseAttempt.id), func.coalesce(func.avg(ExerciseAttempt.score), 0)).where(
            ExerciseAttempt.user_id == user.id, ExerciseAttempt.is_first_attempt.is_(True)
        )
    ).one()
    m = metrics(db, user)
    return {
        "total_xp": m["total_xp"],
        "today_xp": by_day.get(today, 0),
        "daily_goal_xp": daily_goal_xp(user),
        "daily_goal_met": by_day.get(today, 0) >= daily_goal_xp(user),
        "streak": streak.current_streak,
        "longest_streak": streak.longest_streak,
        "practised_today": by_day.get(today, 0) >= STREAK_MIN_XP,
        "week": week,
        "week_xp": sum(d["xp"] for d in week),
        "lessons_completed": m["lessons_completed"],
        "exercises_answered": int(attempts[0] or 0),
        "first_try_accuracy": round(float(attempts[1] or 0), 3),
        "due_reviews": due_review_count(db, user),
    }
