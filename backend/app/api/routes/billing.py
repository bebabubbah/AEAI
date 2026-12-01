"""Subscriptions in development mode.

No payment provider is integrated. When ``AEAI_BILLING_DEV_MODE`` is true, learners can
switch plans for testing; the resulting Subscription rows are flagged
``is_development=True`` with provider ``"development"`` and are always shown in the UI as
"Development mode: no payment taken". This is NOT a real transaction.

A real provider (e.g. Stripe) would implement checkout + webhooks that create
Subscription rows with is_development=False.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException

from app.api.deps import DB, CurrentUser
from app.api.serializers import me_payload
from app.core.config import get_settings
from app.models import Subscription
from app.models.enums import Plan, SubscriptionStatus
from app.schemas.common import StrictModel
from app.services import entitlements

router = APIRouter(prefix="/billing", tags=["billing"])


class DevCheckoutIn(StrictModel):
    plan: Plan


@router.get("/plans")
def plans(db: DB, user: CurrentUser) -> dict[str, Any]:
    settings = get_settings()
    return {
        "current_plan": entitlements.current_plan(db, user),
        "development_mode": settings.billing_dev_mode,
        "payment_provider_configured": False,
        "plans": [
            {
                "id": k,
                **v,
                "tutor_messages_per_day": settings.free_tutor_messages_per_day
                if k == "free"
                else settings.premium_tutor_messages_per_day,
            }
            for k, v in entitlements.PLAN_FEATURES.items()
        ],
        "notice": "Payments are not enabled yet. In development mode you can switch plans to test features; "
        "no money is charged and no real subscription is created.",
    }


@router.post("/dev/checkout")
def dev_checkout(body: DevCheckoutIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    if not get_settings().billing_dev_mode:
        raise HTTPException(503, "Payments are not available yet.")
    if body.plan == Plan.INSTITUTIONAL:
        raise HTTPException(400, "Institutional plans are set up by Al Ramsa for organisations.")
    now = datetime.now(UTC)
    for s in db.query(Subscription).filter(
        Subscription.user_id == user.id, Subscription.status == SubscriptionStatus.ACTIVE.value
    ):
        s.status = SubscriptionStatus.CANCELED.value
        s.canceled_at = now
    if body.plan != Plan.FREE:
        db.add(
            Subscription(
                user_id=user.id,
                plan=body.plan.value,
                status=SubscriptionStatus.ACTIVE.value,
                provider="development",
                is_development=True,
                provider_reference=None,
                current_period_end=now + timedelta(days=30),
            )
        )
    db.commit()
    return {
        "message": "Development-mode plan change recorded. No payment was taken.",
        "me": me_payload(db, user),
    }
