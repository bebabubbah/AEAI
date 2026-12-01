"""Role-based access control, content management, the review workflow and auditing."""

from sqlalchemy.orm import Session

from app.models import AuditLog
from tests.conftest import ApiClient, make_staff, onboard, register


def test_students_cannot_use_admin(api: ApiClient):
    register(api)
    for path in [
        "/api/admin/overview",
        "/api/admin/users",
        "/api/admin/tree",
        "/api/admin/review/queue",
        "/api/admin/content/lessons",
    ]:
        assert api.get(path).status_code == 403, path
    assert api.post("/api/admin/content/vocabulary", json={}).status_code == 403


def test_unauthenticated_gets_401(api: ApiClient):
    assert api.get("/api/admin/overview").status_code == 401
    assert api.get("/api/me/dashboard").status_code == 401


def test_editor_creates_content_reviewer_publishes(api: ApiClient, db: Session):
    editor_email, _ = register(api)
    make_staff(db, editor_email, "content_editor")
    vocab = api.post(
        "/api/admin/content/vocabulary",
        json={
            "arabic": "سيارة",
            "transliteration": "sayyāra",
            "translations": {"en": "car"},
            "transliteration_variants": ["sayara", "siyara"],
            "tags": ["transport"],
        },
    )
    assert vocab.status_code == 201, vocab.text
    vid = vocab.json()["id"]
    assert vocab.json()["status"] == "draft"
    # Not visible to learners while draft
    assert (
        api.post("/api/language/transliterate", json={"text": "سيارة"}).json()["segments"][0]["method"]
        == "rule"
    )
    # Editor submits, but cannot approve
    assert api.post(f"/api/admin/review/vocabulary/{vid}", json={"action": "submit"}).status_code == 200
    assert api.post(f"/api/admin/review/vocabulary/{vid}", json={"action": "approve"}).status_code == 403
    # Editor cannot manage users
    assert api.get("/api/admin/users").status_code == 403

    api.post("/api/auth/logout")
    reviewer_email, _ = register(api)
    make_staff(db, reviewer_email, "language_reviewer")
    assert (
        api.post(f"/api/admin/review/vocabulary/{vid}", json={"action": "reject"}).status_code == 422
    )  # needs comment
    assert (
        api.post(f"/api/admin/review/vocabulary/{vid}", json={"action": "publish"}).status_code == 409
    )  # must approve first
    assert (
        api.post(
            f"/api/admin/review/vocabulary/{vid}",
            json={"action": "approve", "comment": "Checked with speaker"},
        ).json()["status"]
        == "approved"
    )
    assert (
        api.post(f"/api/admin/review/vocabulary/{vid}", json={"action": "publish"}).json()["status"]
        == "published"
    )
    conv = api.post("/api/language/transliterate", json={"text": "سيارة"}).json()
    assert conv["output"] == "sayyāra" and conv["segments"][0]["method"] == "lexicon"
    # Editing published language content sends it back for review
    r = api.patch(f"/api/admin/content/vocabulary/{vid}", json={"transliteration": "sayyaara"})
    assert r.status_code == 200 and r.json()["status"] == "awaiting_review"
    detail = api.get(f"/api/admin/content/vocabulary/{vid}").json()
    assert [rv["to"] for rv in detail["reviews"]][:1] == ["awaiting_review"]
    actions = [a.action for a in db.query(AuditLog).filter(AuditLog.entity_id == str(vid)).all()]
    assert {"create", "review:submit", "review:approve", "review:publish", "update"} <= set(actions)


def test_exercise_validation_and_test_grading(api: ApiClient, db: Session):
    email, _ = register(api)
    make_staff(db, email, "content_editor")
    lesson = api.get("/api/admin/content/lessons").json()["items"][0]
    bad = api.post(
        "/api/admin/content/exercises",
        json={
            "lesson_id": lesson["id"],
            "type": "multiple_choice",
            "instruction": {"en": "Pick"},
            "payload": {"options": [{"id": "a", "text": "x"}, {"id": "b", "text": "y"}]},
            "answers": [{"text": "z", "script": "id"}],
        },
    )
    assert bad.status_code == 422
    bad = api.post(
        "/api/admin/content/exercises",
        json={
            "lesson_id": lesson["id"],
            "type": "word_order",
            "instruction": {"en": "Order"},
            "payload": {"tiles": ["أ", "ب"]},
            "answers": [{"text": "أ ج", "script": "ar"}],
        },
    )
    assert bad.status_code == 422
    good = api.post(
        "/api/admin/content/exercises",
        json={
            "lesson_id": lesson["id"],
            "type": "translation",
            "instruction": {"en": "Translate"},
            "payload": {"source": {"text": "car", "script": "en"}},
            "answers": [
                {"text": "سيارة", "script": "ar"},
                {"kind": "accepted", "text": "موتر", "script": "ar"},
            ],
        },
    )
    assert good.status_code == 201, good.text
    eid = good.json()["id"]
    t = api.post(f"/api/admin/content/exercises/{eid}/test", json={"text": "سياره"}).json()
    assert t["verdict"] == "spelling_variant"
    t = api.post(f"/api/admin/content/exercises/{eid}/test", json={"text": "موتر"}).json()
    assert t["verdict"] == "accepted_variant"
    # Draft exercises are not served to learners
    assert api.get(f"/api/exercises/{eid}/hints/0").status_code == 404


def test_admin_user_management_and_overview(api: ApiClient, db: Session):
    student_email, _ = register(api)
    api.post("/api/auth/logout")
    admin_email, _ = register(api)
    make_staff(db, admin_email, "admin")
    users = api.get(f"/api/admin/users?q={student_email}").json()["items"]
    assert len(users) == 1
    uid = users[0]["id"]
    r = api.patch(f"/api/admin/users/{uid}", json={"role": "language_reviewer"})
    assert r.json()["role"] == "language_reviewer"
    me = api.get("/api/auth/me").json()
    assert api.patch(f"/api/admin/users/{me['id']}", json={"role": "student"}).status_code == 400
    ov = api.get("/api/admin/overview").json()
    assert ov["users"]["total"] >= 2 and "awaiting_review" in ov["content"]["lessons"]
    assert api.get("/api/admin/audit").json()


def test_review_queue_lists_seeded_content(api: ApiClient, db: Session):
    email, _ = register(api)
    make_staff(db, email, "language_reviewer")
    q = api.get("/api/admin/review/queue").json()
    assert q["counts"]["lessons"] >= 10 and q["counts"]["vocabulary"] >= 100


def test_audio_upload_requires_consent_and_valid_file(api: ApiClient, db: Session):
    email, _ = register(api)
    make_staff(db, email, "content_editor")
    vocab = api.get("/api/admin/content/vocabulary?limit=1").json()["items"][0]
    wav = (
        b"RIFF"
        + (36).to_bytes(4, "little")
        + b"WAVEfmt "
        + b"\x10\x00\x00\x00\x01\x00\x01\x00"
        + b"\x40\x1f\x00\x00\x80\x3e\x00\x00\x02\x00\x10\x00"
        + b"data\x00\x00\x00\x00"
    )
    files = {"file": ("hello.wav", wav, "audio/wav")}
    no_consent = api.post(
        "/api/admin/audio", files=files, data={"license": "CC-BY-4.0", "consent_confirmed": "false"}
    )
    assert no_consent.status_code == 422
    not_audio = api.post(
        "/api/admin/audio",
        files={"file": ("x.wav", b"hello world, not audio", "audio/wav")},
        data={"license": "CC-BY-4.0", "consent_confirmed": "true"},
    )
    assert not_audio.status_code == 415
    ok = api.post(
        "/api/admin/audio",
        files=files,
        data={
            "license": "Al Ramsa recording agreement v1",
            "consent_confirmed": "true",
            "speaker_label": "Speaker A",
            "speaker_is_native_emirati": "true",
            "attach_to": "vocabulary",
            "attach_id": str(vocab["id"]),
        },
    )
    assert ok.status_code == 201, ok.text
    asset = ok.json()
    audio = api.get(f"/api/media/audio/{asset['id']}")
    assert audio.status_code == 200 and audio.content == wav
    assert api.get(f"/api/admin/content/vocabulary/{vocab['id']}").json()["audio_asset_id"] == asset["id"]


def test_organisation_teacher_report(api: ApiClient, db: Session):
    student_email, _ = register(api)
    onboard(api)
    api.post("/api/auth/logout")
    teacher_email, _ = register(api)
    api.post("/api/auth/logout")
    admin_email, _ = register(api)
    make_staff(db, admin_email, "admin")
    org = api.post(
        "/api/admin/organizations", json={"name": "Test Institute", "slug": "test-institute-x"}
    ).json()
    assert (
        api.post(f"/api/admin/organizations/{org['id']}/members", json={"email": student_email}).status_code
        == 201
    )
    assert (
        api.post(
            f"/api/admin/organizations/{org['id']}/members", json={"email": teacher_email, "role": "teacher"}
        ).status_code
        == 201
    )
    api.post("/api/auth/logout")
    api.post("/api/auth/login", json={"email": student_email, "password": "correct horse battery"})
    assert api.get("/api/auth/me").json()["plan"] == "institutional"
    assert api.get(f"/api/org/{org['id']}/report").status_code == 403
    api.post("/api/auth/logout")
    api.post("/api/auth/login", json={"email": teacher_email, "password": "correct horse battery"})
    report = api.get(f"/api/org/{org['id']}/report").json()
    assert {m["email"] for m in report["members"]} == {student_email, teacher_email}
