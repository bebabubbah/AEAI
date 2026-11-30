from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import User
from app.services import entitlements


def me_payload(db: Session, user: User) -> dict[str, Any]:
    p, prefs = user.profile, user.preferences
    plan = entitlements.current_plan(db, user)
    sub = entitlements.active_subscription(db, user)
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_staff": entitlements.is_staff(user),
        "profile": {
            "display_name": p.display_name,
            "bio": p.bio,
            "country": p.country,
            "timezone": p.timezone,
        },
        "preferences": {
            "native_language": prefs.native_language,
            "interface_language": prefs.interface_language,
            "explanation_language": prefs.explanation_language,
            "prior_arabic": prefs.prior_arabic,
            "self_reported_level": prefs.self_reported_level,
            "motivation": prefs.motivation,
            "script_preference": prefs.script_preference,
            "daily_goal_minutes": prefs.daily_goal_minutes,
            "placement_level": prefs.placement_level,
            "onboarding_completed": prefs.onboarding_completed,
        },
        "plan": plan,
        "subscription": {
            "plan": sub.plan,
            "status": sub.status,
            "provider": sub.provider,
            "is_development": sub.is_development,
            "current_period_end": sub.current_period_end.isoformat() if sub.current_period_end else None,
        }
        if sub
        else None,
        "created_at": user.created_at.isoformat(),
    }
