"""Plans and entitlements (freemium). Billing providers plug in behind Subscription rows;
development mode records clearly-flagged subscriptions where no money changes hands."""

from __future__ import annotations

from datetime import UTC, datetime, time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Lesson, OrganizationMember, Subscription, TutorConversation, TutorMessage, User
from app.models.enums import Plan, Role, SubscriptionStatus

STAFF_ROLES = {Role.ADMIN.value, Role.CONTENT_EDITOR.value, Role.LANGUAGE_REVIEWER.value}

PLAN_FEATURES = {
    Plan.FREE.value: {
        "name": "Free",
        "features": [
            "All Beginner lessons",
            "Practice & review",
            "Limited daily tutor messages",
            "Progress tracking",
        ],
    },
    Plan.PREMIUM.value: {
        "name": "Premium",
        "features": [
            "The full curriculum",
            "Extended tutor usage",
            "Personalised revision coach",
            "Advanced writing practice",
            "Expanded listening practice",
        ],
    },
    Plan.INSTITUTIONAL.value: {
        "name": "Institutional",
        "features": [
            "Everything in Premium",
            "Organisation accounts",
            "Student enrolment",
            "Teacher progress reports",
        ],
    },
}


def active_subscription(db: Session, user: User) -> Subscription | None:
    now = datetime.now(UTC)
    subs = db.scalars(
        select(Subscription)
        .where(Subscription.user_id == user.id, Subscription.status == SubscriptionStatus.ACTIVE.value)
        .order_by(Subscription.created_at.desc())
    ).all()
    for s in subs:
        end = s.current_period_end
        if end is None or (end if end.tzinfo else end.replace(tzinfo=UTC)) > now:
            return s
    return None


def current_plan(db: Session, user: User) -> str:
    sub = active_subscription(db, user)
    if sub:
        return sub.plan
    if db.scalar(select(OrganizationMember.id).where(OrganizationMember.user_id == user.id).limit(1)):
        return Plan.INSTITUTIONAL.value
    return Plan.FREE.value


def is_staff(user: User) -> bool:
    return user.role in STAFF_ROLES


def can_access_lesson(db: Session, user: User, lesson: Lesson, plan: str | None = None) -> bool:
    if lesson.is_free or is_staff(user):
        return True
    return (plan or current_plan(db, user)) != Plan.FREE.value


def tutor_daily_limit(db: Session, user: User, plan: str | None = None) -> int:
    settings = get_settings()
    if is_staff(user):
        return settings.premium_tutor_messages_per_day
    plan = plan or current_plan(db, user)
    return (
        settings.free_tutor_messages_per_day
        if plan == Plan.FREE.value
        else settings.premium_tutor_messages_per_day
    )


def tutor_messages_today(db: Session, user: User) -> int:
    start = datetime.combine(datetime.now(UTC).date(), time.min, tzinfo=UTC)
    return int(
        db.scalar(
            select(func.count(TutorMessage.id))
            .join(TutorConversation, TutorConversation.id == TutorMessage.conversation_id)
            .where(
                TutorConversation.user_id == user.id,
                TutorMessage.role == "user",
                TutorMessage.created_at >= start,
            )
        )
        or 0
    )
