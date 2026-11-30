"""Arabic-script normalisation and comparison.

Two normalisation levels are used so that a *spelling variant* is never confused
with a *vocabulary or grammar error*:

* ``strict``: removes things that never change the word: short-vowel diacritics,
  tatweel, punctuation, keyboard code-point variants (Persian ی/ک), and extra spaces.
  Two strings equal under strict normalisation are the same answer.
* ``loose``: additionally folds orthographic conventions writers genuinely vary on:
  hamza seats (أ إ آ ٱ ؤ ئ), alef maqsura (ى/ي), taa marbuta (ة/ه), and
  Gulf letters (چ/ك, گ/ق, ڤ/ف). Equal under loose normalisation = spelling variant.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

ARABIC_DIACRITICS = re.compile("[ؐ-ًؚ-ٰٟۖ-ۭ]")
TATWEEL = "ـ"
ARABIC_CHAR = re.compile("[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
LATIN_CHAR = re.compile("[A-Za-zÀ-ɏḀ-ỿ]")
PUNCTUATION = re.compile(r"[،؛؟۔.,!?;:\"'«»()\[\]{}\-–—…/\\*~`]+")
WHITESPACE = re.compile(r"\s+")

# Keyboard/encoding variants that are visually identical: always treated as equal.
CODEPOINT_EQUIVALENTS = str.maketrans({"\u06cc": "\u064a", "\u06a9": "\u0643"})

# (from, to, explanation) - orthographic conventions that vary between writers.
LOOSE_FOLDS: list[tuple[str, str, str]] = [
    ("أ", "ا", "hamza_on_alef"),  # أ -> ا
    ("إ", "ا", "hamza_on_alef"),  # إ -> ا
    ("آ", "ا", "hamza_on_alef"),  # آ -> ا
    ("ٱ", "ا", "hamza_on_alef"),  # ٱ -> ا
    ("ؤ", "و", "hamza_seat"),  # ؤ -> و
    ("ئ", "ي", "hamza_seat"),  # ئ -> ي
    ("ى", "ي", "alef_maqsura"),  # ى -> ي
    ("ة", "ه", "taa_marbuta"),  # ة -> ه
    ("چ", "ك", "gulf_letter"),  # چ -> ك
    ("گ", "ق", "gulf_letter"),  # گ -> ق
    ("ڤ", "ف", "gulf_letter"),  # ڤ -> ف
    ("پ", "ب", "gulf_letter"),  # پ -> ب
]

FOLD_EXPLANATIONS = {
    "hamza_on_alef": "Hamza on alef (أ / إ / آ) is often written as plain ا in everyday writing.",
    "hamza_seat": "The hamza seat (ؤ / ئ) varies between writers.",
    "alef_maqsura": "Final ى and ي are frequently interchanged in everyday writing.",
    "taa_marbuta": "Final ة (taa marbuta) is often written as ه in informal writing.",
    "gulf_letter": "Gulf writers sometimes use extra letters such as چ (ch) or گ (g) to show local pronunciation.",
    "diacritics": "Short-vowel marks (harakat) are optional and were ignored.",
}


def is_arabic_text(text: str) -> bool:
    letters = ARABIC_CHAR.findall(text)
    latin = LATIN_CHAR.findall(text)
    return len(letters) > 0 and len(letters) >= len(latin)


def detect_script(text: str) -> str:
    """Return 'ar', 'latn' or 'none' for the dominant script of the text."""
    ar = len(ARABIC_CHAR.findall(text))
    la = len(LATIN_CHAR.findall(text))
    if ar == 0 and la == 0:
        return "none"
    return "ar" if ar >= la else "latn"


def strip_diacritics(text: str) -> str:
    return ARABIC_DIACRITICS.sub("", text).replace(TATWEEL, "")


def strict_normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.translate(CODEPOINT_EQUIVALENTS)
    text = strip_diacritics(text)
    text = PUNCTUATION.sub(" ", text)
    return WHITESPACE.sub(" ", text).strip()


def loose_normalize(text: str) -> str:
    text = strict_normalize(text)
    for src, dst, _ in LOOSE_FOLDS:
        text = text.replace(src, dst)
    return text


def fold_reasons(a: str, b: str) -> list[str]:
    """Explain which orthographic conventions differ between two strict-normalised strings."""
    # Folds are 1:1 character mappings, so loose-equal strings have equal length and
    # every differing position can be attributed to exactly one convention.
    fold_of = {src: (dst, reason) for src, dst, reason in LOOSE_FOLDS}
    reasons: list[str] = []
    if len(a) != len(b):
        return reasons
    for ca, cb in zip(a, b, strict=True):
        if ca == cb:
            continue
        for ch, other in ((ca, cb), (cb, ca)):
            if ch in fold_of:
                dst, reason = fold_of[ch]
                if (other == dst or fold_of.get(other, ("",))[0] == dst) and reason not in reasons:
                    reasons.append(reason)
                break
    return reasons


def tokenize(text: str) -> list[str]:
    norm = strict_normalize(text)
    return norm.split(" ") if norm else []


@dataclass(frozen=True)
class ArabicComparison:
    exact: bool
    variant: bool
    reasons: list[str]


def compare(response: str, expected: str) -> ArabicComparison:
    r, e = strict_normalize(response), strict_normalize(expected)
    if r == e:
        had_marks = strip_diacritics(response) != response or strip_diacritics(expected) != expected
        return ArabicComparison(True, False, ["diacritics"] if had_marks else [])
    if loose_normalize(response) == loose_normalize(expected):
        return ArabicComparison(False, True, fold_reasons(r, e))
    return ArabicComparison(False, False, [])


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def is_near_miss(response: str, expected: str) -> bool:
    """A small edit distance relative to length: probably a typo rather than a different word."""
    if not response or not expected:
        return False
    distance = levenshtein(response, expected)
    longest = max(len(response), len(expected))
    if longest <= 3:
        # Too short to tell a typo from a different word (e.g. أنا vs أبا).
        return False
    if longest <= 5:
        return distance <= 1
    return distance <= max(1, round(longest * 0.25))
