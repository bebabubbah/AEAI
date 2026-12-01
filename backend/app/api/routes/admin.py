"""Administration & content management (role-protected).

Permissions:
  content editors      create/edit content, submit for review
  language reviewers   + approve / reject / publish
  administrators       + users, roles, organisations
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import ConfigDict, Field, ValidationError
from sqlalchemy import Text, cast, func, or_, select

from app.api.deps import DB, AdminUser, EditorUser, ReviewerUser
from app.core.config import get_settings
from app.language.lexicon import get_lexicon, invalidate_cache
from app.models import (
    AudioAsset,
    AuditLog,
    ContentReview,
    Course,
    ExampleSentence,
    Exercise,
    ExerciseAnswer,
    ExerciseAttempt,
    GrammarTopic,
    Lesson,
    LessonProgress,
    Level,
    Organization,
    OrganizationMember,
    RoleplayScenario,
    TutorMessage,
    Unit,
    User,
    VocabularyItem,
    XpEvent,
)
from app.models.enums import AnswerKind, ContentStatus, ExerciseType, OrgRole, Role
from app.schemas.common import StrictModel
from app.services import entitlements, progress
from app.services.audit import audit
from app.services.grading import GradingError, grade
from app.services.storage import get_storage, sniff_audio

router = APIRouter(prefix="/admin", tags=["admin"])

I18n = dict[str, str]
LANGUAGE_FIELDS = {
    "arabic",
    "transliteration",
    "transliteration_variants",
    "arabic_variants",
    "translations",
    "payload",
    "answers",
    "explanation",
    "steps",
    "examples",
    "msa_equivalent",
    "grading",
}
REVIEWED = {ContentStatus.APPROVED.value, ContentStatus.PUBLISHED.value}


# ====================================================================== schemas


class CourseIn(StrictModel):
    slug: str = Field(pattern=r"^[a-z0-9-]{2,80}$")
    title: I18n
    description: I18n = {}
    dialect: str = "emirati"


class LevelIn(StrictModel):
    course_id: int
    code: str = Field(pattern=r"^[a-z_]{2,32}$")
    title: I18n
    description: I18n = {}
    outcomes: dict[str, list[str]] = {}
    cefr_inspired: str | None = None
    position: int = 0


class UnitIn(StrictModel):
    level_id: int
    slug: str = Field(pattern=r"^[a-z0-9-]{2,80}$")
    title: I18n
    description: I18n = {}
    position: int = 0


class LessonIn(StrictModel):
    unit_id: int
    slug: str = Field(pattern=r"^[a-z0-9-]{2,80}$")
    title: I18n
    description: I18n = {}
    objectives: dict[str, list[str]] = {}
    notes: I18n = {}
    difficulty: int = Field(default=1, ge=1, le=5)
    estimated_minutes: int = Field(default=5, ge=1, le=60)
    xp_reward: int = Field(default=20, ge=0, le=200)
    is_free: bool = True
    position: int = 0
    vocabulary_ids: list[int] = []
    grammar_topic_ids: list[int] = []


class VocabularyIn(StrictModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, populate_by_name=True)

    arabic: str = Field(min_length=1, max_length=160)
    sense_key: str = Field(default="", max_length=80)
    transliteration: str = Field(min_length=1, max_length=160)
    transliteration_variants: list[str] = []
    arabic_variants: list[str] = []
    translations: I18n
    part_of_speech: str | None = None
    msa_equivalent: str | None = None
    usage_notes: I18n = {}
    register_: str | None = Field(default=None, alias="register")
    gender_form: str | None = None
    tags: list[str] = []
    audio_asset_id: int | None = None


class ExampleIn(StrictModel):
    lesson_id: int | None = None
    arabic: str = Field(min_length=1, max_length=2000)
    transliteration: str = Field(min_length=1, max_length=2000)
    translations: I18n
    speaker: str | None = Field(default=None, max_length=8)
    notes: I18n = {}
    audio_asset_id: int | None = None
    position: int = 0


class GrammarIn(StrictModel):
    slug: str = Field(pattern=r"^[a-z0-9-]{2,80}$")
    title: I18n
    explanation: I18n
    examples: list[dict[str, Any]] = []
    level_code: str | None = None
    tags: list[str] = []


class AnswerIn(StrictModel):
    kind: AnswerKind = AnswerKind.CANONICAL
    text: str = Field(min_length=1, max_length=2000)
    script: Literal["ar", "latn", "en", "id"] = "ar"
    feedback: I18n = {}


class ExerciseIn(StrictModel):
    lesson_id: int | None = None
    type: ExerciseType
    instruction: I18n
    payload: dict[str, Any] = {}
    grading: dict[str, Any] = {}
    hints: dict[str, list[str]] = {}
    explanation: I18n = {}
    skill_tags: list[str] = []
    difficulty: int = Field(default=1, ge=1, le=5)
    points: int = Field(default=10, ge=1, le=100)
    audio_asset_id: int | None = None
    position: int = 0
    answers: list[AnswerIn] = []


class ScenarioIn(StrictModel):
    slug: str = Field(pattern=r"^[a-z0-9-]{2,80}$")
    mode: Literal["roleplay", "conversation"] = "roleplay"
    title: I18n
    setting: I18n = {}
    tutor_role: I18n = {}
    learner_goal: I18n = {}
    level_code: str
    cultural_notes: I18n = {}
    steps: list[dict[str, Any]] = []
    position: int = 0


ENTITIES: dict[str, tuple[Any, type[StrictModel]]] = {
    "courses": (Course, CourseIn),
    "levels": (Level, LevelIn),
    "units": (Unit, UnitIn),
    "lessons": (Lesson, LessonIn),
    "vocabulary": (VocabularyItem, VocabularyIn),
    "examples": (ExampleSentence, ExampleIn),
    "grammar": (GrammarTopic, GrammarIn),
    "exercises": (Exercise, ExerciseIn),
    "scenarios": (RoleplayScenario, ScenarioIn),
}
ENTITY_TYPE = {k: m.__tablename__ for k, (m, _) in ENTITIES.items()}


def _entity(name: str) -> tuple[Any, type[StrictModel]]:
    if name not in ENTITIES:
        raise HTTPException(404, "Unknown content type")
    return ENTITIES[name]


# ====================================================================== validation


def validate_exercise(body: ExerciseIn) -> list[str]:
    errs: list[str] = []
    p, t = body.payload, body.type
    kinds = [a.kind for a in body.answers]
    needs_choice = t == ExerciseType.MULTIPLE_CHOICE or p.get("answer_format") == "choice"
    if needs_choice:
        opts = p.get("options")
        if not isinstance(opts, list) or len(opts) < 2:
            errs.append("Choice exercises need at least two options in payload.options.")
        else:
            ids = {str(o.get("id")) for o in opts if isinstance(o, dict)}
            correct = [a.text for a in body.answers if a.kind in (AnswerKind.CANONICAL, AnswerKind.ACCEPTED)]
            if not correct:
                errs.append("Mark at least one correct option (canonical answer with script 'id').")
            if any(c not in ids for c in correct):
                errs.append("Correct answers must be option ids that exist in payload.options.")
    elif t == ExerciseType.MATCHING:
        pairs = body.grading.get("pairs")
        if not isinstance(pairs, dict) or not pairs:
            errs.append("Matching exercises need grading.pairs {left_id: right_id}.")
        else:
            lids = {str(x.get("id")) for x in p.get("left", [])}
            rids = {str(x.get("id")) for x in p.get("right", [])}
            if set(pairs) - lids or set(pairs.values()) - rids:
                errs.append("grading.pairs references ids not present in payload.left/right.")
    elif t in (ExerciseType.WORD_ORDER, ExerciseType.SENTENCE_CONSTRUCTION):
        tiles = p.get("tiles")
        if not isinstance(tiles, list) or len(tiles) < 2:
            errs.append("Tile exercises need payload.tiles (at least two).")
        for a in body.answers:
            if a.kind != AnswerKind.KNOWN_ERROR and isinstance(tiles, list):
                bank = list(tiles)
                for tok in a.text.split():
                    if tok in bank:
                        bank.remove(tok)
                    else:
                        errs.append(f"Answer “{a.text}” uses “{tok}”, which is not an available tile.")
                        break
    elif t == ExerciseType.WRITING or body.grading.get("rubric"):
        rubric = body.grading.get("rubric")
        if t == ExerciseType.WRITING and (not isinstance(rubric, list) or not rubric):
            errs.append("Writing exercises need grading.rubric [{id, description, patterns}].")
    needs_key = not needs_choice and t != ExerciseType.MATCHING and not body.grading.get("rubric")
    if needs_key and AnswerKind.CANONICAL not in kinds:
        errs.append("Add at least one canonical answer.")
    if t == ExerciseType.LISTENING and not (body.audio_asset_id or p.get("audio_text") or p.get("vocab_id")):
        errs.append(
            "Listening exercises need an audio asset (or payload.audio_text for the synthetic preview)."
        )
    return errs


def _apply(obj: Any, data: dict[str, Any], skip: set[str]) -> dict[str, Any]:
    changes: dict[str, Any] = {}
    for k, v in data.items():
        if k in skip:
            continue
        old = getattr(obj, k, None)
        if old != v:
            changes[k] = {"from": old, "to": v}
            setattr(obj, k, v)
    return changes


def _serialize(obj: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for col in obj.__table__.columns:
        val = getattr(obj, col.key)
        out[col.key] = (
            val.isoformat()
            if isinstance(val, datetime)
            else (str(val) if isinstance(val, uuid.UUID) else val)
        )
    if isinstance(obj, Exercise):
        out["answers"] = [
            {"id": a.id, "kind": a.kind, "text": a.text, "script": a.script, "feedback": a.feedback}
            for a in obj.answers
        ]
    if isinstance(obj, Lesson):
        out["vocabulary_ids"] = [v.id for v in obj.vocabulary]
        out["grammar_topic_ids"] = [g.id for g in obj.grammar_topics]
    return out


def _after_language_edit(obj: Any, changes: dict[str, Any]) -> bool:
    """Editing reviewed language content sends it back for review."""
    if hasattr(obj, "status") and obj.status in REVIEWED and set(changes) & LANGUAGE_FIELDS:
        obj.status = ContentStatus.AWAITING_REVIEW.value
        return True
    return False


# ====================================================================== generic CRUD


@router.get("/content/{entity}")
def list_entities(
    entity: str,
    db: DB,
    _u: EditorUser,
    parent_id: int | None = None,
    status_filter: str | None = None,
    q: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> dict[str, Any]:
    model, _ = _entity(entity)
    stmt = select(model)
    parent_col = {
        "levels": "course_id",
        "units": "level_id",
        "lessons": "unit_id",
        "examples": "lesson_id",
        "exercises": "lesson_id",
    }.get(entity)
    if parent_id is not None and parent_col:
        stmt = stmt.where(getattr(model, parent_col) == parent_id)
    if status_filter and hasattr(model, "status"):
        stmt = stmt.where(model.status == status_filter)
    if q and entity == "vocabulary":
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                VocabularyItem.arabic.ilike(like),
                VocabularyItem.transliteration.ilike(like),
                cast(VocabularyItem.translations, Text).ilike(like),
            )
        )
    order = getattr(model, "position", None) or model.id
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(order, model.id).offset(offset).limit(min(limit, 500))).all()
    return {"items": [_serialize(r) for r in rows], "total": total}


@router.get("/content/{entity}/{obj_id}")
def get_entity(entity: str, obj_id: int, db: DB, _u: EditorUser) -> dict[str, Any]:
    model, _ = _entity(entity)
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(404, "Not found")
    out = _serialize(obj)
    if hasattr(obj, "status"):
        reviews = db.scalars(
            select(ContentReview)
            .where(ContentReview.entity_type == ENTITY_TYPE[entity], ContentReview.entity_id == obj_id)
            .order_by(ContentReview.created_at.desc())
            .limit(20)
        )
        out["reviews"] = [
            {
                "from": r.from_status,
                "to": r.to_status,
                "comment": r.comment,
                "at": r.created_at.isoformat(),
                "reviewer_id": str(r.reviewer_id) if r.reviewer_id else None,
            }
            for r in reviews
        ]
    return out


def _payload(entity: str, raw: dict[str, Any], partial: bool, existing: Any = None) -> StrictModel:
    _, schema = _entity(entity)
    if partial and existing is not None:
        base = _serialize(existing)
        allowed = set(schema.model_fields)
        merged = {k: v for k, v in base.items() if k in allowed}
        if entity == "exercises":
            merged["answers"] = [
                {"kind": a["kind"], "text": a["text"], "script": a["script"], "feedback": a["feedback"]}
                for a in base.get("answers", [])
            ]
        merged.update(raw)
        raw = merged
    try:
        return schema.model_validate(raw)
    except ValidationError as exc:
        raise HTTPException(
            422,
            detail=[{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()],
        ) from exc


def _save(entity: str, obj: Any, body: StrictModel, db: DB, user: User) -> dict[str, Any]:
    data = body.model_dump(mode="json", by_alias=True)
    skip = {"answers", "vocabulary_ids", "grammar_topic_ids"}
    changes = _apply(obj, data, skip)
    if isinstance(obj, Exercise) and isinstance(body, ExerciseIn):
        new_answers = [a.model_dump(mode="json") for a in body.answers]
        old = [
            {"kind": a.kind, "text": a.text, "script": a.script, "feedback": a.feedback} for a in obj.answers
        ]
        if new_answers != old:
            changes["answers"] = {"from": old, "to": new_answers}
            for a in list(obj.answers):
                db.delete(a)
            db.flush()
            obj.answers = [ExerciseAnswer(**a) for a in new_answers]
    if isinstance(obj, Lesson) and isinstance(body, LessonIn):
        vocab = [db.get(VocabularyItem, i) for i in body.vocabulary_ids]
        grammar = [db.get(GrammarTopic, i) for i in body.grammar_topic_ids]
        if any(v is None for v in vocab) or any(g is None for g in grammar):
            raise HTTPException(422, "Unknown vocabulary or grammar id")
        if [v.id for v in obj.vocabulary] != body.vocabulary_ids:
            changes["vocabulary_ids"] = body.vocabulary_ids
            obj.vocabulary = vocab  # type: ignore[assignment]
        if sorted(g.id for g in obj.grammar_topics) != sorted(body.grammar_topic_ids):
            changes["grammar_topic_ids"] = body.grammar_topic_ids
            obj.grammar_topics = grammar  # type: ignore[assignment]
    return changes


@router.post("/content/{entity}", status_code=201)
def create_entity(entity: str, raw: dict[str, Any], db: DB, user: EditorUser) -> dict[str, Any]:
    model, _ = _entity(entity)
    body = _payload(entity, raw, partial=False)
    if isinstance(body, ExerciseIn) and (errs := validate_exercise(body)):
        raise HTTPException(422, detail=errs)
    obj = model()
    if hasattr(model, "status"):
        obj.status = ContentStatus.DRAFT.value
        if entity in ("courses", "levels", "units"):
            obj.status = ContentStatus.PUBLISHED.value  # structural containers carry no language claims
    db.add(obj)
    try:
        changes = _save(entity, obj, body, db, user)
        db.flush()
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            409, f"Could not create: {exc.__class__.__name__}. Check for duplicate slugs."
        ) from exc
    audit(db, user, "create", ENTITY_TYPE[entity], obj.id, changes)
    db.commit()
    invalidate_cache()
    return _serialize(obj)


@router.patch("/content/{entity}/{obj_id}")
def update_entity(entity: str, obj_id: int, raw: dict[str, Any], db: DB, user: EditorUser) -> dict[str, Any]:
    model, _ = _entity(entity)
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(404, "Not found")
    raw.pop("status", None)  # status only changes through the review workflow
    body = _payload(entity, raw, partial=True, existing=obj)
    if isinstance(body, ExerciseIn) and (errs := validate_exercise(body)):
        raise HTTPException(422, detail=errs)
    prev_status = getattr(obj, "status", None)
    try:
        changes = _save(entity, obj, body, db, user)
        db.flush()
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(409, f"Could not save: {exc.__class__.__name__}") from exc
    if changes and _after_language_edit(obj, changes):
        db.add(
            ContentReview(
                entity_type=ENTITY_TYPE[entity],
                entity_id=obj.id,
                from_status=prev_status,
                to_status=obj.status,
                reviewer_id=user.id,
                comment="Language content edited; returned for review automatically.",
            )
        )
        changes["status"] = {"from": prev_status, "to": obj.status}
    if changes:
        audit(db, user, "update", ENTITY_TYPE[entity], obj.id, changes)
    db.commit()
    invalidate_cache()
    return _serialize(obj)


@router.delete("/content/{entity}/{obj_id}", status_code=204)
def delete_entity(entity: str, obj_id: int, db: DB, user: EditorUser) -> None:
    model, _ = _entity(entity)
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(404, "Not found")
    if (
        getattr(obj, "status", None) == ContentStatus.PUBLISHED.value
        and entity not in ("courses", "levels", "units")
        and user.role not in (Role.ADMIN.value, Role.LANGUAGE_REVIEWER.value)
    ):
        raise HTTPException(403, "Only reviewers or administrators can delete published content.")
    if entity in ("courses", "levels", "units", "lessons") and user.role != Role.ADMIN.value:
        raise HTTPException(403, "Only administrators can delete structural content.")
    snapshot = _serialize(obj)
    db.delete(obj)
    audit(db, user, "delete", ENTITY_TYPE[entity], obj_id, {"snapshot": snapshot})
    db.commit()
    invalidate_cache()


@router.post("/content/exercises/{obj_id}/test")
def test_exercise(obj_id: int, response: dict[str, Any], db: DB, _u: EditorUser) -> dict[str, Any]:
    """Grade a sample response against the current answer key (for checking accepted variants)."""
    ex = db.get(Exercise, obj_id)
    if ex is None:
        raise HTTPException(404, "Not found")
    try:
        return grade(ex, response, get_lexicon(db, True), "en").as_dict()
    except GradingError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/tree")
def content_tree(db: DB, _u: EditorUser) -> list[dict[str, Any]]:
    out = []
    for c in db.scalars(select(Course).order_by(Course.position)):
        levels = []
        for lv in c.levels:
            units = []
            for u in lv.units:
                lessons = []
                for le in u.lessons:
                    ex_status: dict[str, int] = {}
                    for e in le.exercises:
                        ex_status[e.status] = ex_status.get(e.status, 0) + 1
                    lessons.append(
                        {
                            "id": le.id,
                            "slug": le.slug,
                            "title": le.title.get("en"),
                            "status": le.status,
                            "is_free": le.is_free,
                            "exercises": len(le.exercises),
                            "exercise_status": ex_status,
                            "vocabulary": len(le.vocabulary),
                        }
                    )
                units.append(
                    {
                        "id": u.id,
                        "slug": u.slug,
                        "title": u.title.get("en"),
                        "status": u.status,
                        "lessons": lessons,
                    }
                )
            levels.append({"id": lv.id, "code": lv.code, "title": lv.title.get("en"), "units": units})
        out.append({"id": c.id, "slug": c.slug, "title": c.title.get("en"), "levels": levels})
    return out


# ====================================================================== review workflow


class ReviewActionIn(StrictModel):
    action: Literal["submit", "approve", "reject", "publish", "unpublish"]
    comment: str | None = Field(default=None, max_length=2000)
    cascade: bool = False  # for lessons: apply to the lesson's vocabulary, examples and exercises too


TRANSITIONS = {
    "submit": (
        {ContentStatus.DRAFT.value, ContentStatus.REJECTED.value},
        ContentStatus.AWAITING_REVIEW.value,
        "editor",
    ),
    "approve": ({ContentStatus.AWAITING_REVIEW.value}, ContentStatus.APPROVED.value, "reviewer"),
    "reject": (
        {ContentStatus.AWAITING_REVIEW.value, ContentStatus.APPROVED.value},
        ContentStatus.REJECTED.value,
        "reviewer",
    ),
    "publish": ({ContentStatus.APPROVED.value}, ContentStatus.PUBLISHED.value, "reviewer"),
    "unpublish": ({ContentStatus.PUBLISHED.value}, ContentStatus.APPROVED.value, "reviewer"),
}


def _transition(db: DB, user: User, entity_type: str, obj: Any, action: str, comment: str | None) -> bool:
    allowed_from, to, _ = TRANSITIONS[action]
    if obj.status not in allowed_from:
        return False
    prev = obj.status
    obj.status = to
    db.add(
        ContentReview(
            entity_type=entity_type,
            entity_id=obj.id,
            from_status=prev,
            to_status=to,
            reviewer_id=user.id,
            comment=comment,
        )
    )
    audit(
        db,
        user,
        f"review:{action}",
        entity_type,
        obj.id,
        {"status": {"from": prev, "to": to}, "comment": comment},
    )
    return True


@router.post("/review/{entity}/{obj_id}")
def review_action(entity: str, obj_id: int, body: ReviewActionIn, db: DB, user: EditorUser) -> dict[str, Any]:
    model, _ = _entity(entity)
    obj = db.get(model, obj_id)
    if obj is None or not hasattr(obj, "status"):
        raise HTTPException(404, "Not found")
    _, _, needed = TRANSITIONS[body.action]
    if needed == "reviewer" and user.role not in (Role.LANGUAGE_REVIEWER.value, Role.ADMIN.value):
        raise HTTPException(403, "Only language reviewers can approve, reject or publish content.")
    if body.action == "reject" and not (body.comment or "").strip():
        raise HTTPException(422, "Please explain why the content is rejected.")
    ok = _transition(db, user, ENTITY_TYPE[entity], obj, body.action, body.comment)
    if not ok:
        raise HTTPException(409, f"Cannot {body.action} content that is '{obj.status}'.")
    cascaded = 0
    if body.cascade and isinstance(obj, Lesson):
        children: list[tuple[str, Any]] = [("vocabulary_items", v) for v in obj.vocabulary]
        children += [("example_sentences", e) for e in obj.examples] + [
            ("exercises", e) for e in obj.exercises
        ]
        for et, child in children:
            cascaded += int(_transition(db, user, et, child, body.action, body.comment))
    db.commit()
    invalidate_cache()
    return {"status": obj.status, "cascaded": cascaded}


@router.get("/review/queue")
def review_queue(
    db: DB, _u: EditorUser, status_filter: str = ContentStatus.AWAITING_REVIEW.value
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in ("lessons", "vocabulary", "examples", "exercises", "grammar", "scenarios"):
        model, _ = ENTITIES[name]
        rows = db.scalars(
            select(model).where(model.status == status_filter).order_by(model.id).limit(200)
        ).all()
        out[name] = [_queue_item(name, r) for r in rows]
    out["counts"] = {k: len(v) for k, v in out.items() if isinstance(v, list)}
    return out


def _queue_item(name: str, r: Any) -> dict[str, Any]:
    label = {
        "lessons": lambda x: x.title.get("en"),
        "vocabulary": lambda x: f"{x.arabic} · {x.transliteration} · {x.translations.get('en')}",
        "examples": lambda x: f"{x.arabic} · {x.translations.get('en')}",
        "exercises": lambda x: f"[{x.type}] {x.instruction.get('en')} ({x.key or x.id})",
        "grammar": lambda x: x.title.get("en"),
        "scenarios": lambda x: x.title.get("en"),
    }[name](r)
    return {
        "id": r.id,
        "label": label,
        "status": r.status,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }


# ====================================================================== audio


@router.post("/audio", status_code=201)
async def upload_audio(
    db: DB,
    user: EditorUser,
    file: UploadFile = File(...),
    license: str = Form(..., min_length=2, max_length=120),
    consent_confirmed: bool = Form(...),
    speaker_label: str | None = Form(None, max_length=120),
    speaker_is_native_emirati: bool = Form(False),
    transcript_arabic: str | None = Form(None, max_length=2000),
    source_notes: str | None = Form(None, max_length=2000),
    attach_to: Literal["vocabulary", "examples", "exercises"] | None = Form(None),
    attach_id: int | None = Form(None),
) -> dict[str, Any]:
    if not consent_confirmed:
        raise HTTPException(
            422, "Confirm that the speaker consented and Al Ramsa has the right to use this recording."
        )
    max_bytes = get_settings().max_audio_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"Audio files must be under {get_settings().max_audio_upload_mb} MB.")
    mime = sniff_audio(data[:16])
    if mime is None:
        raise HTTPException(415, "Unsupported audio format. Use MP3, WAV, OGG, WebM or M4A.")
    target = None
    if attach_to:
        target = db.get(ENTITIES[attach_to][0], attach_id) if attach_id else None
        if target is None:
            raise HTTPException(404, "Item to attach the audio to was not found.")
    key = get_storage().save_audio(data, mime)
    asset = AudioAsset(
        storage_key=key,
        original_filename=(file.filename or "audio")[:255],
        mime_type=mime,
        size_bytes=len(data),
        transcript_arabic=transcript_arabic,
        speaker_label=speaker_label,
        speaker_is_native_emirati=speaker_is_native_emirati,
        license=license,
        consent_confirmed=True,
        source_notes=source_notes,
        uploaded_by_id=user.id,
        status=ContentStatus.AWAITING_REVIEW.value,
    )
    db.add(asset)
    db.flush()
    if target is not None:
        target.audio_asset_id = asset.id
    audit(
        db,
        user,
        "upload_audio",
        "audio_assets",
        asset.id,
        {
            "filename": asset.original_filename,
            "license": license,
            "attached_to": f"{attach_to}:{attach_id}" if attach_to else None,
        },
    )
    db.commit()
    return _serialize(asset)


@router.get("/audio")
def list_audio(db: DB, _u: EditorUser) -> list[dict[str, Any]]:
    return [
        _serialize(a)
        for a in db.scalars(select(AudioAsset).order_by(AudioAsset.created_at.desc()).limit(200))
    ]


@router.post("/audio/{asset_id}/review")
def review_audio(asset_id: int, body: ReviewActionIn, db: DB, user: ReviewerUser) -> dict[str, Any]:
    asset = db.get(AudioAsset, asset_id)
    if asset is None:
        raise HTTPException(404, "Not found")
    if not _transition(db, user, "audio_assets", asset, body.action, body.comment):
        raise HTTPException(409, f"Cannot {body.action} audio that is '{asset.status}'.")
    db.commit()
    return _serialize(asset)


@router.delete("/audio/{asset_id}", status_code=204)
def delete_audio(asset_id: int, db: DB, user: EditorUser) -> None:
    asset = db.get(AudioAsset, asset_id)
    if asset is None:
        raise HTTPException(404, "Not found")
    get_storage().delete(asset.storage_key)
    audit(db, user, "delete_audio", "audio_assets", asset_id, {"filename": asset.original_filename})
    db.delete(asset)
    db.commit()


# ====================================================================== users


@router.get("/users")
def list_users(
    db: DB, _u: AdminUser, q: str | None = None, limit: int = 50, offset: int = 0
) -> dict[str, Any]:
    stmt = select(User)
    if q:
        stmt = stmt.where(User.email.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    users = db.scalars(stmt.order_by(User.created_at.desc()).offset(offset).limit(min(limit, 200))).all()
    items = []
    for u in users:
        items.append(
            {
                "id": str(u.id),
                "email": u.email,
                "display_name": u.profile.display_name if u.profile else None,
                "role": u.role,
                "is_active": u.is_active,
                "plan": entitlements.current_plan(db, u),
                "created_at": u.created_at.isoformat(),
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                "total_xp": progress.total_xp(db, u),
                "lessons_completed": db.scalar(
                    select(func.count(LessonProgress.id)).where(
                        LessonProgress.user_id == u.id, LessonProgress.status == "completed"
                    )
                ),
                "onboarded": bool(u.preferences and u.preferences.onboarding_completed),
            }
        )
    return {"items": items, "total": total}


class UserUpdateIn(StrictModel):
    role: Role | None = None
    is_active: bool | None = None


@router.patch("/users/{user_id}")
def update_user(user_id: uuid.UUID, body: UserUpdateIn, db: DB, admin: AdminUser) -> dict[str, Any]:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if target.id == admin.id and (body.role not in (None, Role.ADMIN) or body.is_active is False):
        raise HTTPException(400, "You can't remove your own administrator access.")
    changes: dict[str, Any] = {}
    if body.role is not None and body.role.value != target.role:
        changes["role"] = {"from": target.role, "to": body.role.value}
        target.role = body.role.value
    if body.is_active is not None and body.is_active != target.is_active:
        changes["is_active"] = {"from": target.is_active, "to": body.is_active}
        target.is_active = body.is_active
        if not body.is_active:
            from app.services.accounts import revoke_all_sessions

            revoke_all_sessions(db, target)
    if changes:
        audit(db, admin, "update_user", "users", target.id, changes)
    db.commit()
    return {"id": str(target.id), "role": target.role, "is_active": target.is_active}


# ====================================================================== analytics + audit


@router.get("/overview")
def overview(db: DB, _u: EditorUser) -> dict[str, Any]:
    now = datetime.now(UTC)
    week = now - timedelta(days=7)
    content: dict[str, dict[str, int]] = {}
    for name in ("lessons", "vocabulary", "examples", "exercises", "grammar", "scenarios"):
        model, _ = ENTITIES[name]
        content[name] = dict(db.execute(select(model.status, func.count()).group_by(model.status)).all())
    daily = []
    for i in range(13, -1, -1):
        start = (now - timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        active = db.scalar(
            select(func.count(func.distinct(XpEvent.user_id))).where(
                XpEvent.created_at >= start, XpEvent.created_at < end
            )
        )
        daily.append({"date": start.date().isoformat(), "active_learners": int(active or 0)})
    by_type = db.execute(
        select(Exercise.type, func.count(ExerciseAttempt.id), func.avg(ExerciseAttempt.score))
        .join(Exercise, Exercise.id == ExerciseAttempt.exercise_id)
        .where(ExerciseAttempt.is_first_attempt.is_(True))
        .group_by(Exercise.type)
    ).all()
    hardest = db.execute(
        select(
            Exercise.id,
            Exercise.key,
            Exercise.type,
            func.count(ExerciseAttempt.id).label("n"),
            func.avg(ExerciseAttempt.score).label("acc"),
        )
        .join(Exercise, Exercise.id == ExerciseAttempt.exercise_id)
        .where(ExerciseAttempt.is_first_attempt.is_(True))
        .group_by(Exercise.id)
        .having(func.count(ExerciseAttempt.id) >= 3)
        .order_by("acc")
        .limit(10)
    ).all()
    return {
        "users": {
            "total": db.scalar(select(func.count(User.id))),
            "new_7d": db.scalar(select(func.count(User.id)).where(User.created_at >= week)),
            "active_7d": db.scalar(
                select(func.count(func.distinct(XpEvent.user_id))).where(XpEvent.created_at >= week)
            ),
            "by_role": dict(db.execute(select(User.role, func.count()).group_by(User.role)).all()),
        },
        "activity": {
            "attempts_7d": db.scalar(
                select(func.count(ExerciseAttempt.id)).where(ExerciseAttempt.created_at >= week)
            ),
            "lessons_completed_7d": db.scalar(
                select(func.count(LessonProgress.id)).where(LessonProgress.completed_at >= week)
            ),
            "tutor_messages_7d": db.scalar(
                select(func.count(TutorMessage.id)).where(
                    TutorMessage.created_at >= week, TutorMessage.role == "user"
                )
            ),
            "daily": daily,
        },
        "content": content,
        "accuracy_by_type": [
            {"type": t, "attempts": n, "accuracy": round(float(a or 0), 3)} for t, n, a in by_type
        ],
        "hardest_exercises": [
            {"id": i, "key": k, "type": t, "attempts": n, "accuracy": round(float(a or 0), 3)}
            for i, k, t, n, a in hardest
        ],
    }


@router.get("/audit")
def audit_log(
    db: DB, _u: EditorUser, entity_type: str | None = None, limit: int = 100
) -> list[dict[str, Any]]:
    stmt = select(AuditLog, User.email).outerjoin(User, User.id == AuditLog.actor_id)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    rows = db.execute(stmt.order_by(AuditLog.created_at.desc()).limit(min(limit, 500))).all()
    return [
        {
            "id": a.id,
            "actor": email,
            "action": a.action,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "changes": a.changes,
            "at": a.created_at.isoformat(),
        }
        for a, email in rows
    ]


# ====================================================================== organisations


class OrgIn(StrictModel):
    name: str = Field(min_length=2, max_length=160)
    slug: str = Field(pattern=r"^[a-z0-9-]{2,80}$")
    seat_limit: int = Field(default=50, ge=1, le=100000)


class MemberIn(StrictModel):
    email: str
    role: OrgRole = OrgRole.STUDENT


@router.get("/organizations")
def list_orgs(db: DB, _u: AdminUser) -> list[dict[str, Any]]:
    out = []
    for o in db.scalars(select(Organization).order_by(Organization.created_at.desc())):
        n = db.scalar(
            select(func.count(OrganizationMember.id)).where(OrganizationMember.organization_id == o.id)
        )
        out.append({"id": o.id, "name": o.name, "slug": o.slug, "seat_limit": o.seat_limit, "members": n})
    return out


@router.post("/organizations", status_code=201)
def create_org(body: OrgIn, db: DB, admin: AdminUser) -> dict[str, Any]:
    if db.scalar(select(Organization).where(Organization.slug == body.slug)):
        raise HTTPException(409, "Slug already in use")
    org = Organization(name=body.name, slug=body.slug, seat_limit=body.seat_limit)
    db.add(org)
    db.flush()
    audit(db, admin, "create", "organizations", org.id, body.model_dump())
    db.commit()
    return {"id": org.id, "name": org.name, "slug": org.slug, "seat_limit": org.seat_limit, "members": 0}


@router.post("/organizations/{org_id}/members", status_code=201)
def add_member(org_id: int, body: MemberIn, db: DB, admin: AdminUser) -> dict[str, Any]:
    from app.services.accounts import get_user_by_email

    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(404, "Organisation not found")
    user = get_user_by_email(db, body.email)
    if user is None:
        raise HTTPException(404, "No Al Ramsa account with that email. Ask them to register first.")
    count = (
        db.scalar(
            select(func.count(OrganizationMember.id)).where(OrganizationMember.organization_id == org.id)
        )
        or 0
    )
    if count >= org.seat_limit:
        raise HTTPException(409, "Seat limit reached")
    if db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id, OrganizationMember.user_id == user.id
        )
    ):
        raise HTTPException(409, "Already a member")
    db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=body.role.value))
    audit(db, admin, "add_member", "organizations", org.id, {"email": user.email, "role": body.role.value})
    db.commit()
    return {"ok": True}
