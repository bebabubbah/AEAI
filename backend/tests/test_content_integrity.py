"""Every seeded exercise must accept its own model answer and reject its known errors,
and Al Ramsa-sourced content must carry provenance and stay unverified until reviewed."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.language.lexicon import get_lexicon
from app.models import Exercise, Lesson, VocabularyItem
from app.services.grading import grade


def _response(ex: Exercise, text: str) -> dict[str, Any]:
    if ex.type == "matching":
        return {"pairs": ex.grading["pairs"]}
    if ex.type == "multiple_choice" or ex.payload.get("answer_format") == "choice":
        return {"option_id": text}
    if ex.type in ("word_order", "sentence_construction"):
        return {"tokens": text.split()}
    return {"text": text}


def test_every_exercise_accepts_its_canonical_answer_and_rejects_known_errors(db: Session):
    lex = get_lexicon(db, True)
    failures = []
    exercises = db.scalars(select(Exercise).where(Exercise.key.is_not(None))).all()
    assert len(exercises) > 150
    for ex in exercises:
        canonical = [a for a in ex.answers if a.kind == "canonical"]
        if ex.type == "matching":
            if not grade(ex, _response(ex, ""), lex).passed:
                failures.append((ex.key, "matching key"))
            continue
        for a in canonical:
            if "…" in a.text:  # open-ended model answers like "اسمي …" are illustrative
                continue
            r = grade(ex, _response(ex, a.text), lex)
            if not r.passed:
                failures.append((ex.key, "canonical", a.text, r.verdict))
        for a in [a for a in ex.answers if a.kind == "known_error"]:
            r = grade(ex, _response(ex, a.text), lex)
            if r.passed:
                failures.append((ex.key, "known_error passed", a.text))
    assert failures == []


def test_alramsa_lesson_is_free_beginner_and_unverified(db: Session):
    lesson = db.scalar(select(Lesson).where(Lesson.slug == "everyday-phrases"))
    assert lesson is not None and lesson.is_free and lesson.unit.level.code == "beginner"
    assert lesson.status == "awaiting_review"
    assert all(v.status == "awaiting_review" for v in lesson.vocabulary)
    assert "drafted by the prototype team" in lesson.notes["en"]


def test_alramsa_sourced_words_carry_provenance(db: Session):
    tagged = [
        v
        for v in db.scalars(select(VocabularyItem))
        if any(t.startswith(("source:alramsa", "topic:alramsa")) for t in v.tags)
    ]
    attested = [v for v in tagged if "source:alramsa-public" in v.tags]
    assert {"أقولك", "أقولج", "عشان", "دايما", "هذي", "نشتغل"} <= {v.arabic for v in attested}
    for v in attested:
        assert "Al Ramsa" in v.usage_notes.get("en", ""), v.arabic
        assert "meaning added by the prototype team" in v.usage_notes["en"].lower(), v.arabic
    for v in tagged:
        assert v.status == "awaiting_review", v.arabic


def test_gahwa_lexicon_import(db: Session):
    gahwa = [v for v in db.scalars(select(VocabularyItem)) if "source:gahwa" in v.tags]
    assert len(gahwa) >= 1000
    for v in gahwa:
        assert v.status == "awaiting_review", v.arabic
        note = v.usage_notes.get("en", "")
        assert "Gahwa" in note and "MIT" in note and "approximate" in note, v.arabic
        assert v.translations.get("en") and v.transliteration
    # Imported words never duplicate hand-written curriculum words
    curated = {v.arabic for v in db.scalars(select(VocabularyItem)) if "source:gahwa" not in v.tags}
    assert not curated & {v.arabic for v in gahwa}


def test_bulk_lexicon_does_not_drive_spelling_suggestions_or_outrank_lessons(db: Session):
    lex = get_lexicon(db, True)
    assert all(not e.bulk for e in lex.nearest_arabic("شحالكك"))
    top = lex.search("tomorrow")[0]
    assert top.arabic == "باچر" and not top.bulk
    assert lex.lookup_arabic("دير بالك") is not None  # an imported Emirati expression is recognised
