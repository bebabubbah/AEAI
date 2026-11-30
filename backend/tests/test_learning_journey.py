"""End-to-end learner journey through the API (the critical workflow from the product spec)."""

from typing import Any

from sqlalchemy.orm import Session

from app.models import Exercise
from tests.conftest import ApiClient, onboard, register


def correct_response(db: Session, exercise_id: int) -> dict[str, Any]:
    ex = db.get(Exercise, exercise_id)
    assert ex is not None
    canonical = [a for a in ex.answers if a.kind == "canonical"]
    if ex.type == "matching":
        return {"pairs": ex.grading["pairs"]}
    if ex.type == "multiple_choice" or ex.payload.get("answer_format") == "choice":
        return {"option_id": canonical[0].text}
    if ex.type in ("word_order", "sentence_construction"):
        return {"tokens": canonical[0].text.split()}
    return {"text": canonical[0].text}


def wrong_response(db: Session, exercise_id: int) -> dict[str, Any]:
    ex = db.get(Exercise, exercise_id)
    assert ex is not None
    if ex.type == "matching":
        pairs = ex.grading["pairs"]
        keys = list(pairs)
        return {"pairs": {k: pairs[keys[(i + 1) % len(keys)]] for i, k in enumerate(keys)}}
    if ex.type == "multiple_choice" or ex.payload.get("answer_format") == "choice":
        correct = {a.text for a in ex.answers if a.kind in ("canonical", "accepted")}
        return {"option_id": next(o["id"] for o in ex.payload["options"] if o["id"] not in correct)}
    if ex.type in ("word_order", "sentence_construction"):
        return {"tokens": list(reversed(ex.payload["tiles"]))}
    return {"text": "xyz"}


def test_full_learner_journey(api: ApiClient, db: Session):
    # 1. Register
    email, me = register(api, name="Amira")
    # 2. Onboarding
    me = onboard(api, script_preference="both", daily_goal_minutes=10)
    assert me["preferences"]["onboarding_completed"] and me["preferences"]["placement_level"] == "beginner"
    # 3. Dashboard (empty but real)
    dash = api.get("/api/me/dashboard").json()
    assert dash["display_name"] == "Amira"
    assert dash["stats"]["total_xp"] == 0 and dash["stats"]["streak"] == 0
    assert dash["next_lesson"]["slug"] == "greetings"
    assert dash["stats"]["daily_goal_xp"] == 40
    # Course path: first lesson unlocked, second locked, premium flagged
    path = api.get("/api/courses/emirati-arabic/path").json()
    lessons = [le for lv in path["levels"] for u in lv["units"] for le in u["lessons"]]
    assert lessons[0]["unlocked"] and not lessons[1]["unlocked"]
    assert any(le["requires_premium"] for le in lessons)
    assert all(le["review"]["verified"] is False for le in lessons)  # seeded content is unverified
    first = lessons[0]
    # Locked lesson cannot be started
    assert api.post(f"/api/lessons/{lessons[1]['id']}/sessions").status_code == 403
    # 4. Start a beginner lesson
    detail = api.get(f"/api/lessons/{first['id']}").json()
    assert detail["vocabulary"] and detail["examples"] and detail["objectives"]
    session = api.post(f"/api/lessons/{first['id']}/sessions").json()
    sid = session["session_id"]
    exercises = session["exercises"]
    assert len(exercises) >= 5
    # Answer keys are never sent to the client
    assert all("answers" not in e and "grading" not in e for e in exercises)
    # 5. Complete exercises: get the first one wrong, the rest right
    first_ex = exercises[0]["id"]
    r = api.post(
        f"/api/sessions/{sid}/attempts",
        json={"exercise_id": first_ex, "response": wrong_response(db, first_ex)},
    ).json()
    assert r["passed"] is False and r["xp"] == 0 and r["expected"]
    r = api.post(
        f"/api/sessions/{sid}/attempts",
        json={"exercise_id": first_ex, "response": correct_response(db, first_ex)},
    ).json()
    assert r["passed"] is True and r["first_attempt"] is False and r["xp"] == 0  # no XP for retries
    hint = api.get(f"/api/exercises/{exercises[1]['id']}/hints/0")
    assert hint.status_code == 200
    xp_from_exercises = 0
    for e in exercises[1:]:
        r = api.post(
            f"/api/sessions/{sid}/attempts",
            json={
                "exercise_id": e["id"],
                "response": correct_response(db, e["id"]),
                "hints_used": 1 if e["id"] == exercises[1]["id"] else 0,
            },
        )
        assert r.status_code == 200, r.text
        assert r.json()["passed"], (e["type"], r.json())
        xp_from_exercises += r.json()["xp"]
    assert xp_from_exercises > 0
    # 7. Review corrections at completion
    done = api.post(f"/api/sessions/{sid}/complete").json()
    assert done["completion_bonus"] == 20
    assert len(done["mistakes"]) == 1 and done["mistakes"][0]["exercise"]["id"] == first_ex
    assert done["score"] < 1
    assert any(a["code"] == "first_lesson" for a in done["new_achievements"])
    assert api.post(f"/api/sessions/{sid}/complete").status_code == 409
    # Next lesson unlocked
    path = api.get("/api/courses/emirati-arabic/path").json()
    lessons = [le for lv in path["levels"] for u in lv["units"] for le in u["lessons"]]
    assert lessons[0]["status"] == "completed" and lessons[1]["unlocked"]
    # Mistake entered the review queue (due in a few hours, not now)
    assert api.get("/api/review/summary").json()["total_in_queue"] == 1

    # 6. Submit a writing answer via the writing lab analyser
    analysis = api.post("/api/language/analyze", json={"text": "شحالك؟ انا بخير"}).json()
    assert analysis["script"] == "ar" and analysis["tokens"]
    # Transliteration converter
    conv = api.post("/api/language/transliterate", json={"text": "صباح الخير"}).json()
    assert conv["output"] == "ṣabāḥ il-khēr" and conv["fully_from_dictionary"]

    # 8. Open the AI tutor  9. Complete a roleplay
    scenarios = api.get("/api/tutor/scenarios?mode=roleplay").json()
    meeting = next(s for s in scenarios if s["slug"] == "meeting-someone")
    conv = api.post(
        "/api/tutor/conversations", json={"mode": "roleplay", "scenario_id": meeting["id"]}
    ).json()
    cid = conv["id"]
    for msg in ["وعليكم السلام", "bkhair il7amdulillah", "اسمي أميرة", "أنا من مصر"]:
        r = api.post(f"/api/tutor/conversations/{cid}/messages", json={"text": msg})
        assert r.status_code == 200, r.text
    final = r.json()
    assert final["conversation"]["completed"] is True
    assert any(e["type"] == "scenario_completed" for e in final["tutor_message"]["data"]["events"])

    # 10. Check saved progress
    dash = api.get("/api/me/dashboard").json()
    total = dash["stats"]["total_xp"]
    assert total == xp_from_exercises + 20 + 15
    assert dash["stats"]["streak"] == 1 and dash["stats"]["today_xp"] == total
    assert dash["course_completed_lessons"] == 1
    assert dash["next_lesson"]["slug"] == "how-are-you"
    assert dash["recent_achievements"]

    # 11. Log out  12. Log back in, progress persists
    assert api.post("/api/auth/logout").status_code == 204
    assert api.get("/api/me/dashboard").status_code == 401
    assert (
        api.post("/api/auth/login", json={"email": email, "password": "correct horse battery"}).status_code
        == 200
    )
    again = api.get("/api/me/dashboard").json()
    assert again["stats"]["total_xp"] == total and again["course_completed_lessons"] == 1
    convs = api.get("/api/tutor/conversations").json()
    assert any(c["id"] == cid and c["completed"] for c in convs)


def test_placement_unlocks_higher_level(api: ApiClient, db: Session):
    register(api)
    onboard(api, prior_arabic="some_emirati", self_reported_level="elementary")
    qs = api.get("/api/me/placement").json()["questions"]
    from app.content.loader import load_placement

    key = {q["id"]: q["answer"] for q in load_placement()["questions"]}
    answers = {q["id"]: key[q["id"]] for q in qs if q["level"] in ("beginner", "elementary")}
    res = api.post("/api/me/placement", json={"answers": answers}).json()
    assert res["placement_level"] == "elementary"
    path = api.get("/api/courses/emirati-arabic/path").json()
    beginner = next(lv for lv in path["levels"] if lv["code"] == "beginner")
    assert all(le["unlocked"] for u in beginner["units"] for le in u["lessons"])


def test_premium_gating_and_dev_billing(api: ApiClient, db: Session):
    register(api)
    onboard(api)
    path = api.get("/api/courses/emirati-arabic/path").json()
    premium = next(
        le for lv in path["levels"] for u in lv["units"] for le in u["lessons"] if le["requires_premium"]
    )
    assert api.post(f"/api/lessons/{premium['id']}/sessions").status_code == 402
    plans = api.get("/api/billing/plans").json()
    assert plans["development_mode"] and not plans["payment_provider_configured"]
    r = api.post("/api/billing/dev/checkout", json={"plan": "premium"}).json()
    assert "No payment" in r["message"]
    assert r["me"]["plan"] == "premium"
    assert (
        r["me"]["subscription"]["is_development"] is True
        and r["me"]["subscription"]["provider"] == "development"
    )
    path = api.get("/api/courses/emirati-arabic/path").json()
    assert not any(
        le["requires_premium"] for lv in path["levels"] for u in lv["units"] for le in u["lessons"]
    )
    api.post("/api/billing/dev/checkout", json={"plan": "free"})
    assert api.get("/api/auth/me").json()["plan"] == "free"


def test_review_session_after_mistake(api: ApiClient, db: Session):
    from datetime import UTC, datetime, timedelta

    from app.models import ReviewItem

    register(api)
    onboard(api)
    path = api.get("/api/courses/emirati-arabic/path").json()
    lesson_id = path["next_lesson_id"]
    s = api.post(f"/api/lessons/{lesson_id}/sessions").json()
    ex_id = s["exercises"][0]["id"]
    api.post(
        f"/api/sessions/{s['session_id']}/attempts",
        json={"exercise_id": ex_id, "response": wrong_response(db, ex_id)},
    )
    assert api.post("/api/review/sessions").status_code == 409  # not due yet
    me = api.get("/api/auth/me").json()
    import uuid

    item = db.query(ReviewItem).filter(ReviewItem.user_id == uuid.UUID(me["id"])).one()
    item.due_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    rs = api.post("/api/review/sessions").json()
    assert [e["id"] for e in rs["exercises"]] == [ex_id]
    r = api.post(
        f"/api/sessions/{rs['session_id']}/attempts",
        json={"exercise_id": ex_id, "response": correct_response(db, ex_id)},
    ).json()
    assert r["passed"] and r["xp"] == 3
    db.refresh(item)
    assert item.box == 2 and item.due_at > datetime.now(UTC)


def test_users_cannot_access_each_others_sessions(api: ApiClient, db: Session):
    register(api)
    onboard(api)
    lesson_id = api.get("/api/courses/emirati-arabic/path").json()["next_lesson_id"]
    sid = api.post(f"/api/lessons/{lesson_id}/sessions").json()["session_id"]
    api.post("/api/auth/logout")
    register(api)
    r = api.post(f"/api/sessions/{sid}/complete")
    assert r.status_code == 404
