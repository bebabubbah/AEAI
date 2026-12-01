"""Deterministic exercise grading.

Structured exercises are graded against answer keys (canonical answers, accepted
alternatives, recorded spelling variants and known errors) using the Arabic and
Latin comparators. No language model is involved, so results are reproducible and
auditable. Writing exercises use a rubric plus lexicon analysis.

Verdict priority (best first):
  correct > accepted_variant > spelling_variant > partial (near miss) > incorrect
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from typing import Any

from app.language import arabic as ar
from app.language import latin as la
from app.language.lexicon import Lexicon
from app.models import Exercise, ExerciseAnswer
from app.models.enums import AnswerKind, ExerciseType, Verdict


def tr(value: dict[str, str] | str | None, lang: str) -> str:
    """Pick the text for `lang` from a {lang: text} map; plain strings (seed shorthand) are English."""
    if not value:
        return ""
    if isinstance(value, str):
        return value
    return value.get(lang) or value.get("en") or next(iter(value.values()), "")


@dataclass
class GradeResult:
    verdict: Verdict
    score: float
    message: str
    expected: list[dict[str, str]] = field(default_factory=list)  # model answers to reveal
    explanation: str = ""
    diff: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # e.g. why a spelling variant was accepted
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.verdict in (Verdict.CORRECT, Verdict.ACCEPTED_VARIANT, Verdict.SPELLING_VARIANT)

    def as_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict.value,
            "passed": self.passed,
            "score": round(self.score, 3),
            "message": self.message,
            "expected": self.expected,
            "explanation": self.explanation,
            "diff": self.diff,
            "notes": self.notes,
            "details": self.details,
        }


class GradingError(ValueError):
    pass


# ---------------------------------------------------------------- text comparison


@dataclass
class TextMatch:
    level: str  # exact | variant | near | none
    notes: list[str] = field(default_factory=list)


def compare_text(response: str, expected: str, script: str, lexicon: Lexicon | None = None) -> TextMatch:
    if script == "ar":
        if ar.detect_script(response) == "latn" and lexicon is not None:
            # Learner answered in Latin script for an Arabic-script key: compare against the
            # dictionary transliteration of the key, but only if it is fully dictionary-backed.
            conv = lexicon.arabic_to_latin(expected)
            if conv.fully_from_dictionary:
                m = compare_text(response, conv.output, "latn")
                if m.level != "none":
                    m.notes.append(
                        "Answered in Latin transliteration; compared with the dictionary spelling."
                    )
                return m
            return TextMatch("none")
        cmp = ar.compare(response, expected)
        if cmp.exact:
            return TextMatch(
                "exact", [ar.FOLD_EXPLANATIONS[r] for r in cmp.reasons if r in ar.FOLD_EXPLANATIONS]
            )
        if cmp.variant:
            return TextMatch(
                "variant", [ar.FOLD_EXPLANATIONS[r] for r in cmp.reasons if r in ar.FOLD_EXPLANATIONS]
            )
        if ar.is_near_miss(ar.loose_normalize(response), ar.loose_normalize(expected)):
            return TextMatch("near")
        return TextMatch("none")
    if script == "latn":
        if ar.detect_script(response) == "ar" and lexicon is not None:
            conv = lexicon.latin_to_arabic(expected)
            if conv.fully_from_dictionary:
                m = compare_text(response, conv.output, "ar")
                if m.level != "none":
                    m.notes.append("Answered in Arabic script; compared with the dictionary spelling.")
                return m
            return TextMatch("none")
        if la.plain_normalize(response) == la.plain_normalize(expected):
            return TextMatch("exact")
        if la.skeleton(response) == la.skeleton(expected) or la.compact_skeleton(
            response
        ) == la.compact_skeleton(expected):
            notes = [
                "Different Latin spelling of the same words. Emirati Arabic has no single standard romanisation."
            ]
            if la.uses_arabizi_digits(response):
                notes.append(
                    "Arabizi numerals (e.g. 7 = ḥ, 3 = ʿ, 5 = kh) are an accepted way to write these sounds."
                )
            return TextMatch("variant", notes)
        if ar.is_near_miss(la.skeleton(response), la.skeleton(expected)):
            return TextMatch("near")
        return TextMatch("none")
    # English / explanation language
    r, e = la.english_normalize(response), la.english_normalize(expected)
    if r == e:
        return TextMatch("exact")
    strip_articles = lambda s: " ".join(w for w in s.split() if w not in {"a", "an", "the"})  # noqa: E731
    if strip_articles(r) == strip_articles(e):
        return TextMatch("variant", ["Minor wording difference (articles) accepted."])
    if ar.is_near_miss(r, e):
        return TextMatch("near")
    return TextMatch("none")


def token_diff(response: str, expected: str, script: str) -> list[dict[str, Any]]:
    if script == "ar":
        rt, et = ar.tokenize(response), ar.tokenize(expected)
        key = ar.loose_normalize
    elif script == "latn":
        rt, et = la.tokens(response), la.tokens(expected)
        key = la.skeleton
    else:
        rt, et = la.english_normalize(response).split(), la.english_normalize(expected).split()
        key = la.english_normalize
    sm = difflib.SequenceMatcher(a=[key(t) for t in rt], b=[key(t) for t in et], autojunk=False)
    out: list[dict[str, Any]] = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            out.extend({"token": rt[i], "status": "ok"} for i in range(i1, i2))
        elif op == "replace":
            for k in range(max(i2 - i1, j2 - j1)):
                got = rt[i1 + k] if i1 + k < i2 else None
                exp = et[j1 + k] if j1 + k < j2 else None
                if got is None:
                    out.append({"token": exp, "status": "missing"})
                elif exp is None:
                    out.append({"token": got, "status": "extra"})
                else:
                    near = ar.is_near_miss(key(got), key(exp))
                    out.append({"token": got, "status": "misspelled" if near else "wrong", "expected": exp})
        elif op == "delete":
            out.extend({"token": rt[i], "status": "extra"} for i in range(i1, i2))
        elif op == "insert":
            out.extend({"token": et[j], "status": "missing"} for j in range(j1, j2))
    return out


def _expected_list(answers: list[ExerciseAnswer]) -> list[dict[str, str]]:
    return [
        {"text": a.text, "script": a.script}
        for a in answers
        if a.kind in (AnswerKind.CANONICAL.value, AnswerKind.ACCEPTED.value)
    ][:3]


def grade_text(exercise: Exercise, text: str, lexicon: Lexicon | None, lang: str) -> GradeResult:
    text = (text or "").strip()
    answers = list(exercise.answers)
    if not answers:
        raise GradingError("Exercise has no answer key")
    expected = _expected_list(answers)
    explanation = tr(exercise.explanation, lang)
    if not text:
        return GradeResult(Verdict.INCORRECT, 0.0, "No answer given.", expected, explanation)

    best: tuple[int, ExerciseAnswer, TextMatch] | None = None
    rank = {
        (AnswerKind.CANONICAL.value, "exact"): 0,
        (AnswerKind.ACCEPTED.value, "exact"): 1,
        (AnswerKind.SPELLING_VARIANT.value, "exact"): 2,
        (AnswerKind.CANONICAL.value, "variant"): 2,
        (AnswerKind.ACCEPTED.value, "variant"): 2,
        (AnswerKind.SPELLING_VARIANT.value, "variant"): 2,
        (AnswerKind.KNOWN_ERROR.value, "exact"): 3,
        (AnswerKind.KNOWN_ERROR.value, "variant"): 3,
        (AnswerKind.CANONICAL.value, "near"): 4,
        (AnswerKind.ACCEPTED.value, "near"): 4,
        (AnswerKind.SPELLING_VARIANT.value, "near"): 4,
    }
    for answer in answers:
        m = compare_text(text, answer.text, answer.script, lexicon)
        r = rank.get((answer.kind, m.level))
        if r is not None and (best is None or r < best[0]):
            best = (r, answer, m)

    if best is None:
        canonical = next((a for a in answers if a.kind == AnswerKind.CANONICAL.value), answers[0])
        same_script = canonical
        resp_script = ar.detect_script(text)
        for a in answers:
            if a.kind != AnswerKind.KNOWN_ERROR.value and a.script == resp_script:
                same_script = a
                break
        return GradeResult(
            Verdict.INCORRECT,
            0.0,
            "Not quite.",
            expected,
            explanation,
            diff=token_diff(text, same_script.text, same_script.script),
        )

    r, answer, m = best
    if r == 0:
        return GradeResult(Verdict.CORRECT, 1.0, "Correct!", expected, explanation, notes=m.notes)
    if r == 1:
        return GradeResult(
            Verdict.ACCEPTED_VARIANT,
            1.0,
            "Correct. That is an accepted alternative.",
            expected,
            explanation,
            notes=m.notes,
        )
    if r == 2:
        notes = m.notes or ["This is an accepted spelling variant."]
        feedback = tr(answer.feedback, lang)
        if feedback:
            notes = [feedback, *notes]
        return GradeResult(
            Verdict.SPELLING_VARIANT,
            1.0,
            "Correct, with a different spelling.",
            expected,
            explanation,
            notes=notes,
        )
    if r == 3:
        return GradeResult(
            Verdict.INCORRECT,
            0.0,
            tr(answer.feedback, lang) or "That is a common mistake.",
            expected,
            explanation,
            details={"known_error": True},
        )
    return GradeResult(
        Verdict.PARTIAL,
        0.5,
        "Almost! Check your spelling.",
        expected,
        explanation,
        diff=token_diff(text, answer.text, answer.script),
    )


# ---------------------------------------------------------------- per-type graders


def _grade_choice(exercise: Exercise, response: dict[str, Any], lang: str) -> GradeResult:
    option_id = str(response.get("option_id", ""))
    options = {str(o.get("id")) for o in exercise.payload.get("options", [])}
    if option_id not in options:
        raise GradingError("Unknown option")
    correct_ids = {
        a.text for a in exercise.answers if a.kind in (AnswerKind.CANONICAL.value, AnswerKind.ACCEPTED.value)
    }
    explanation = tr(exercise.explanation, lang)
    expected = [{"text": cid, "script": "id"} for cid in sorted(correct_ids)]
    if option_id in correct_ids:
        return GradeResult(Verdict.CORRECT, 1.0, "Correct!", expected, explanation)
    known = next(
        (a for a in exercise.answers if a.kind == AnswerKind.KNOWN_ERROR.value and a.text == option_id), None
    )
    message = tr(known.feedback, lang) if known else "Not quite."
    return GradeResult(Verdict.INCORRECT, 0.0, message or "Not quite.", expected, explanation)


def _grade_tokens(
    exercise: Exercise, response: dict[str, Any], lexicon: Lexicon | None, lang: str
) -> GradeResult:
    tokens = response.get("tokens")
    if not isinstance(tokens, list) or not all(isinstance(t, str) for t in tokens):
        raise GradingError("tokens must be a list of strings")
    bank = list(exercise.payload.get("tiles", []))
    for t in tokens:  # every token must come from the tile bank (each tile used at most once)
        if t in bank:
            bank.remove(t)
        else:
            raise GradingError("Token not in tile bank")
    return grade_text(exercise, " ".join(tokens), lexicon, lang)


def _grade_matching(exercise: Exercise, response: dict[str, Any], lang: str) -> GradeResult:
    pairs = response.get("pairs")
    if not isinstance(pairs, dict):
        raise GradingError("pairs must be an object")
    key: dict[str, str] = exercise.grading.get("pairs", {})
    if not key:
        raise GradingError("Exercise has no matching key")
    correct = sum(1 for left, right in key.items() if str(pairs.get(left)) == right)
    score = correct / len(key)
    wrong = [left for left, right in key.items() if str(pairs.get(left)) != right]
    explanation = tr(exercise.explanation, lang)
    expected = [{"text": f"{k}→{v}", "script": "id"} for k, v in key.items()]
    if correct == len(key):
        return GradeResult(Verdict.CORRECT, 1.0, "All pairs matched!", expected, explanation)
    verdict = Verdict.PARTIAL if correct > 0 else Verdict.INCORRECT
    return GradeResult(
        verdict,
        score,
        f"{correct} of {len(key)} pairs correct.",
        expected,
        explanation,
        details={"wrong": wrong, "correct_pairs": key},
    )


def _criterion_met(text: str, patterns: list[str], lexicon: Lexicon | None) -> bool:
    script = ar.detect_script(text)
    for pattern in patterns:
        pscript = ar.detect_script(pattern)
        if pscript == "ar":
            if script == "ar":
                hay = f" {ar.loose_normalize(text)} "
                needle = ar.loose_normalize(pattern)
                if f" {needle} " in hay or (needle and needle in hay and len(needle) >= 4):
                    return True
            elif lexicon is not None:
                conv = lexicon.arabic_to_latin(pattern)
                if conv.fully_from_dictionary and f" {la.skeleton(conv.output)} " in f" {la.skeleton(text)} ":
                    return True
        elif script == "latn":
            if f" {la.skeleton(pattern)} " in f" {la.skeleton(text)} ":
                return True
            compact = la.compact_skeleton(pattern)
            if len(compact) >= 4 and compact in la.compact_skeleton(text):
                return True
    return False


def grade_writing(exercise: Exercise, text: str, lexicon: Lexicon | None, lang: str) -> GradeResult:
    from app.services.writing import analyze_text  # local import to avoid cycle

    text = (text or "").strip()
    rubric: list[dict[str, Any]] = exercise.grading.get("rubric", [])
    min_words = int(exercise.grading.get("min_words", 1))
    explanation = tr(exercise.explanation, lang)
    expected = _expected_list(list(exercise.answers))
    if not text:
        return GradeResult(Verdict.INCORRECT, 0.0, "Write something to submit.", expected, explanation)
    words = ar.tokenize(text) if ar.detect_script(text) == "ar" else la.tokens(text)
    analysis = analyze_text(text, lexicon, lang) if lexicon else None

    criteria = []
    for c in rubric:
        met = _criterion_met(text, list(c.get("patterns", [])), lexicon)
        criteria.append(
            {
                "id": c.get("id"),
                "description": tr(c.get("description"), lang),
                "met": met,
                "required": bool(c.get("required", True)),
            }
        )
    required = [c for c in criteria if c["required"]] or criteria
    met_count = sum(1 for c in required if c["met"])
    errors = [i for i in (analysis.issues if analysis else []) if i["severity"] == "error"]
    rubric_score = met_count / len(required) if required else 1.0
    length_ok = len(words) >= min_words
    score = rubric_score * (1.0 if length_ok else 0.7) * (1.0 if not errors else 0.85)

    details = {
        "criteria": criteria,
        "analysis": analysis.as_dict() if analysis else None,
        "word_count": len(words),
        "min_words": min_words,
    }
    if met_count == len(required) and length_ok and not errors:
        return GradeResult(
            Verdict.CORRECT,
            1.0,
            "Well written. You covered everything the task asked for.",
            expected,
            explanation,
            details=details,
        )
    if met_count == 0:
        return GradeResult(
            Verdict.INCORRECT,
            round(score, 3),
            "Your answer doesn't address the task yet.",
            expected,
            explanation,
            details=details,
        )
    missing = [str(c["description"]) for c in required if not c["met"]]
    message = "Good start."
    if missing:
        message += " Still missing: " + "; ".join(missing) + "."
    if not length_ok:
        message += f" Try writing at least {min_words} words."
    if errors:
        message += " Check the highlighted words."
    return GradeResult(Verdict.PARTIAL, round(score, 3), message, expected, explanation, details=details)


def grade(exercise: Exercise, response: Any, lexicon: Lexicon | None, lang: str = "en") -> GradeResult:
    if not isinstance(response, dict):
        raise GradingError("Response must be an object")
    etype = exercise.type
    answer_format = exercise.payload.get("answer_format")
    if etype == ExerciseType.MATCHING.value:
        return _grade_matching(exercise, response, lang)
    if etype in (ExerciseType.WORD_ORDER.value, ExerciseType.SENTENCE_CONSTRUCTION.value):
        return _grade_tokens(exercise, response, lexicon, lang)
    if etype == ExerciseType.WRITING.value:
        return grade_writing(exercise, str(response.get("text", "")), lexicon, lang)
    if etype == ExerciseType.MULTIPLE_CHOICE.value or answer_format == "choice":
        return _grade_choice(exercise, response, lang)
    if etype in {t.value for t in ExerciseType}:
        return grade_text(exercise, str(response.get("text", "")), lexicon, lang)
    raise GradingError(f"Unsupported exercise type {etype}")
