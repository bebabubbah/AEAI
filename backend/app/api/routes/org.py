"""Institutional access: teachers and organisation admins see their members' progress."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from app.api.deps import DB, CurrentUser
from app.models import LessonProgress, Organization, OrganizationMember, Streak, User
from app.models.enums import OrgRole
from app.services import progress

router = APIRouter(prefix="/org", tags=["organisations"])


@router.get("/mine")
def my_orgs(db: DB, user: CurrentUser) -> list[dict[str, Any]]:
    rows = db.execute(
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == user.id)
    ).all()
    return [{"id": o.id, "name": o.name, "role": role} for o, role in rows]


@router.get("/{org_id}/report")
def org_report(org_id: int, db: DB, user: CurrentUser) -> dict[str, Any]:
    membership = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id, OrganizationMember.user_id == user.id
        )
    )
    if user.role != "admin" and (
        membership is None or membership.role not in (OrgRole.TEACHER.value, OrgRole.ORG_ADMIN.value)
    ):
        raise HTTPException(403, "Only teachers and organisation admins can view this report.")
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(404, "Organisation not found")
    members = []
    for m, u in db.execute(
        select(OrganizationMember, User)
        .join(User, User.id == OrganizationMember.user_id)
        .where(OrganizationMember.organization_id == org_id)
    ).all():
        streak = db.get(Streak, u.id)
        members.append(
            {
                "display_name": u.profile.display_name,
                "email": u.email,
                "role": m.role,
                "total_xp": progress.total_xp(db, u),
                "lessons_completed": db.scalar(
                    select(func.count(LessonProgress.id)).where(
                        LessonProgress.user_id == u.id, LessonProgress.status == "completed"
                    )
                )
                or 0,
                "current_streak": streak.current_streak if streak else 0,
                "last_active": streak.last_active_date.isoformat()
                if streak and streak.last_active_date
                else None,
            }
        )
    return {"organization": {"id": org.id, "name": org.name}, "members": members}
