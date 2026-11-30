"""Deterministic grading for every exercise type, including accepted variants and known errors."""

import pytest

from app.language.lexicon import LexEntry, Lexicon
from app.models import Exercise, ExerciseAnswer
from app.models.enums import Verdict
from app.services.grading import GradingError, grade


def ex(type_: str, answers: list[tuple[str, str, str]] | None = None, payload=None, grading=None) -> Exercise:
    e = Exercise(
        type=type_,
        instruction={"en": "x"},
        payload=payload or {},
        grading=grading or {},
        hints={},
        explanation={"en": "because"},
        skill_tags=[],
        points=10,
    )
    e.answers = [
        ExerciseAnswer(kind=k, text=t, script=s, feedback={"en": f"fb:{t}"}) for k, t, s in (answers or [])
    ]
    return e


LEX = Lexicon(
    [
        LexEntry(1, "vocab", "أبا", "abā", {"en": "I want"}, "published", msa_equivalent="أريد"),
        LexEntry(2, "vocab", "قهوة", "gahwa", {"en": "coffee"}, "published"),
        LexEntry(3, "vocab", "لو سمحت", "law samaḥt", {"en": "please"}, "published"),
        LexEntry(4, "vocab", "اسمي", "ismī", {"en": "my name"}, "published"),
        LexEntry(5, "vocab", "من", "min", {"en": "from"}, "published"),
    ]
)

COFFEE = ex(
    "translation",
    [
        ("canonical", "أبا قهوة لو سمحت", "ar"),
        ("canonical", "abā gahwa law samaḥt", "latn"),
        ("accepted", "أبغي قهوة لو سمحت", "ar"),
        ("known_error", "أريد قهوة لو سمحت", "ar"),
    ],
)


def test_exact_arabic_answer_is_correct():
    r = grade(COFFEE, {"text": "أبا قهوة لو سمحت"}, LEX)
    assert r.verdict == Verdict.CORRECT and r.score == 1


def test_diacritics_and_punctuation_do_not_matter():
    assert grade(COFFEE, {"text": "أَبا قهوة، لو سمحت!"}, LEX).verdict == Verdict.CORRECT


def test_accepted_alternative():
    r = grade(COFFEE, {"text": "أبغي قهوة لو سمحت"}, LEX)
    assert r.verdict == Verdict.ACCEPTED_VARIANT and r.passed


def test_orthographic_variant_is_spelling_variant_and_passes():
    r = grade(COFFEE, {"text": "ابا قهوه لو سمحت"}, LEX)
    assert r.verdict == Verdict.SPELLING_VARIANT and r.passed
    assert r.notes


def test_latin_answer_and_arabizi_variant():
    assert grade(COFFEE, {"text": "aba gahwa law samaht"}, LEX).verdict == Verdict.CORRECT
    r = grade(COFFEE, {"text": "aba gahwa law sama7t"}, LEX)
    assert r.verdict == Verdict.SPELLING_VARIANT and r.passed


def test_known_error_gets_targeted_feedback():
    r = grade(COFFEE, {"text": "أريد قهوة لو سمحت"}, LEX)
    assert r.verdict == Verdict.INCORRECT and r.message == "fb:أريد قهوة لو سمحت"


def test_near_miss_is_partial_with_diff():
    r = grade(COFFEE, {"text": "أبا قهوة لو سمت"}, LEX)
    assert r.verdict == Verdict.PARTIAL and not r.passed
    assert any(d["status"] == "misspelled" for d in r.diff)


def test_wrong_answer_and_empty_answer():
    assert grade(COFFEE, {"text": "مرحبا"}, LEX).verdict == Verdict.INCORRECT
    assert grade(COFFEE, {"text": ""}, LEX).verdict == Verdict.INCORRECT


def test_arabic_key_accepts_latin_answer_via_dictionary():
    e = ex("conversation_response", [("canonical", "أبا قهوة", "ar")])
    r = grade(e, {"text": "aba gahwa"}, LEX)
    assert r.passed


def test_english_translation_answers():
    e = ex("translation", [("canonical", "very expensive", "en"), ("accepted", "it's very expensive", "en")])
    assert grade(e, {"text": "Very expensive!"}, LEX).verdict == Verdict.CORRECT
    assert grade(e, {"text": "It is very expensive"}, LEX).verdict == Verdict.ACCEPTED_VARIANT


def test_multiple_choice():
    e = ex(
        "multiple_choice",
        [("canonical", "b", "id"), ("known_error", "a", "id")],
        payload={"options": [{"id": "a"}, {"id": "b"}, {"id": "c"}]},
    )
    assert grade(e, {"option_id": "b"}, LEX).verdict == Verdict.CORRECT
    r = grade(e, {"option_id": "a"}, LEX)
    assert r.verdict == Verdict.INCORRECT and r.message == "fb:a"
    with pytest.raises(GradingError):
        grade(e, {"option_id": "z"}, LEX)


def test_grammar_choice_format():
    e = ex(
        "grammar",
        [("canonical", "a", "id")],
        payload={"answer_format": "choice", "options": [{"id": "a"}, {"id": "b"}]},
    )
    assert grade(e, {"option_id": "a"}, LEX).passed


def test_word_order_and_tile_validation():
    e = ex(
        "word_order",
        [("canonical", "من وين انت", "ar"), ("accepted", "انت من وين", "ar")],
        payload={"tiles": ["انت", "من", "وين"]},
    )
    assert grade(e, {"tokens": ["من", "وين", "انت"]}, LEX).verdict == Verdict.CORRECT
    assert grade(e, {"tokens": ["انت", "من", "وين"]}, LEX).verdict == Verdict.ACCEPTED_VARIANT
    assert not grade(e, {"tokens": ["وين", "من", "انت"]}, LEX).passed
    with pytest.raises(GradingError):
        grade(e, {"tokens": ["من", "من", "انت"]}, LEX)  # tile reused


def test_sentence_construction_with_distractor():
    e = ex(
        "sentence_construction",
        [("canonical", "عطني ماي لو سمحت", "ar")],
        payload={"tiles": ["ماي", "لو", "عطني", "قهوة", "سمحت"]},
    )
    assert grade(e, {"tokens": ["عطني", "ماي", "لو", "سمحت"]}, LEX).passed
    assert not grade(e, {"tokens": ["عطني", "قهوة", "لو", "سمحت"]}, LEX).passed


def test_matching_partial_credit():
    e = ex("matching", grading={"pairs": {"l1": "r1", "l2": "r2"}})
    assert grade(e, {"pairs": {"l1": "r1", "l2": "r2"}}, LEX).verdict == Verdict.CORRECT
    r = grade(e, {"pairs": {"l1": "r1", "l2": "r1"}}, LEX)
    assert r.verdict == Verdict.PARTIAL and r.score == 0.5


def test_transliteration_spelling():
    e = ex(
        "transliteration_spelling", [("canonical", "shḥālak", "latn"), ("spelling_variant", "shalak", "latn")]
    )
    assert grade(e, {"text": "shhalak"}, LEX).verdict == Verdict.CORRECT
    assert grade(e, {"text": "sh7alak"}, LEX).verdict == Verdict.SPELLING_VARIANT
    assert not grade(e, {"text": "shlonak"}, LEX).passed


def test_arabic_spelling_with_variant_key():
    e = ex("arabic_spelling", [("canonical", "باچر", "ar"), ("spelling_variant", "باكر", "ar")])
    assert grade(e, {"text": "باچر"}, LEX).verdict == Verdict.CORRECT
    assert grade(e, {"text": "باكر"}, LEX).passed


def test_writing_rubric():
    e = ex(
        "writing",
        [("canonical", "اسمي سارة، أنا من كندا", "ar")],
        grading={
            "rubric": [
                {"id": "name", "description": {"en": "name"}, "patterns": ["اسمي", "ismī"]},
                {"id": "from", "description": {"en": "origin"}, "patterns": ["من", "min"]},
            ],
            "min_words": 3,
        },
    )
    full = grade(e, {"text": "اسمي سارة أنا من كندا"}, LEX)
    assert full.verdict == Verdict.CORRECT, full.message
    half = grade(e, {"text": "اسمي سارة وأهلا"}, LEX)
    assert half.verdict == Verdict.PARTIAL and 0 < half.score < 1
    latin = grade(e, {"text": "ismi Sara, ana min Kanada"}, LEX)
    assert latin.verdict == Verdict.CORRECT, latin.message
    assert grade(e, {"text": "مرحبا"}, LEX).verdict == Verdict.INCORRECT


def test_response_must_be_object():
    with pytest.raises(GradingError):
        grade(COFFEE, "text", LEX)  # type: ignore[arg-type]
