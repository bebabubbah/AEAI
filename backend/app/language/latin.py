"""Latin transliteration / Arabizi normalisation.

Emirati Arabic has no single standard Latin spelling. Al Ramsa therefore compares Latin
text on two levels:

* ``plain``: lower-case, scholarly diacritics removed (ḥ→h, ā→a), punctuation and
  apostrophe-like marks dropped. Equal under ``plain`` = the same spelling.
* ``skeleton``: a coarse phonetic key that folds conventions writers genuinely vary on:
  Arabizi digits (7=ḥ, 3=ʿ, 5=kh, 6=ṭ, 9=ṣ, 2=ʾ), vowel spellings (ee/i, oo/u, e/i, o/u),
  doubled letters, dh/th, and article spellings (il-/el-/al-). Equal under ``skeleton``
  = an acceptable spelling variant.

This is deliberately *not* used to convert unknown words into Arabic script; that
needs the dictionary in :mod:`app.language.lexicon`.
"""

from __future__ import annotations

import re
import unicodedata

# Scholarly characters → Arabizi digit equivalents (so "ḥ" and "7" share a skeleton).
SCHOLARLY_TO_ARABIZI = {
    "ḥ": "7",
    "ʿ": "3",
    "ʕ": "3",
    "‘": "3",
    "ʾ": "2",
    "ʔ": "2",
    "ṭ": "6",
    "ṣ": "9",
    "ḍ": "d",
    "ẓ": "z",
    "ḏ": "dh",
    "ṯ": "th",
    "ġ": "gh",
    "ḫ": "kh",
    "ẖ": "kh",
    "č": "ch",
    "š": "sh",
    # Gulf long ē / ō (historical diphthongs) are spelt ee/ei/ai/ay and oo/ou/aw/ow.
    "ē": "ee",
    "ō": "oo",
}

APOSTROPHES = re.compile(r"[’'`´ʼ]")
NON_WORD = re.compile(r"[^a-z0-9\s]")
WHITESPACE = re.compile(r"\s+")


def _strip_marks(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def plain_normalize(text: str) -> str:
    """Case, diacritics and punctuation insensitive form that preserves the spelling."""
    text = text.lower().strip()
    text = text.replace("ʿ", "").replace("ʾ", "").replace("‘", "")
    text = APOSTROPHES.sub("", text)
    text = _strip_marks(text)
    text = text.replace("-", " ")
    text = NON_WORD.sub(" ", text)
    return WHITESPACE.sub(" ", text).strip()


def _arabizi(text: str) -> str:
    text = text.lower()
    for src, dst in SCHOLARLY_TO_ARABIZI.items():
        text = text.replace(src, dst)
    text = APOSTROPHES.sub("", text)  # a bare apostrophe is usually hamza or an elided vowel
    return _strip_marks(text)


_SKELETON_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"7"), "h"),
    (re.compile(r"5"), "kh"),
    (re.compile(r"6"), "t"),
    (re.compile(r"9"), "s"),
    (re.compile(r"2"), ""),
    # ʿayn is frequently omitted in casual Latin spelling; treat as a spelling variant.
    (re.compile(r"3"), ""),
    (re.compile(r"8"), "gh"),
    (re.compile(r"dh"), "th"),
    (re.compile(r"(ai|ay|ei|ey)(?![aeiou])"), "i"),
    (re.compile(r"(aw|ow|au)(?![aeiou])"), "u"),
    (re.compile(r"ou"), "u"),
    (re.compile(r"(ee|ii|ie)"), "i"),
    (re.compile(r"(oo|uu)"), "u"),
    (re.compile(r"aa"), "a"),
    (re.compile(r"e"), "i"),
    (re.compile(r"o"), "u"),
    # Definite article: il- / el- / al- / l-, written attached or separate, and
    # sun-letter assimilation (in-nūr, ish-shams, as-salām) all collapse to "l".
    (re.compile(r"\b[aeiu](sh|th|dh|[tdrzsnl])\s+(?=\1)"), "l"),
    (re.compile(r"\b(al|el|il|ul)\s+"), "l"),
    (re.compile(r"\b[aeiu](sh|th|dh|[tdrzsn])(?=\1)"), "l"),
    (re.compile(r"\b(al|el|il)(?=[a-z])"), "l"),
    (re.compile(r"\b(wa|wi|u)\s+"), "w "),
    (re.compile(r"(.)\1+"), r"\1"),
]


def skeleton(text: str) -> str:
    text = _arabizi(text)
    text = text.replace("-", " ")
    text = NON_WORD.sub(" ", text)
    text = WHITESPACE.sub(" ", text).strip()
    for pattern, repl in _SKELETON_RULES:
        text = pattern.sub(repl, text)
    # "y" between consonants or word-final after i behaves like a vowel spelling choice.
    text = re.sub(r"iy\b", "i", text)
    return text


def compact_skeleton(text: str) -> str:
    """Skeleton with word boundaries removed ("in shāʾ allāh" == "inshallah")."""
    return skeleton(text).replace(" ", "")


def tokens(text: str) -> list[str]:
    norm = plain_normalize(text)
    return norm.split(" ") if norm else []


def uses_arabizi_digits(text: str) -> bool:
    return bool(re.search(r"[a-z][2356789]|[2356789][a-z]", text.lower()))


def english_normalize(text: str) -> str:
    """Normalise an English answer: case, punctuation, common contractions."""
    text = text.lower().strip()
    text = APOSTROPHES.sub("'", text)
    contractions = {
        "i'm": "i am",
        "you're": "you are",
        "what's": "what is",
        "it's": "it is",
        "he's": "he is",
        "she's": "she is",
        "don't": "do not",
        "doesn't": "does not",
        "can't": "cannot",
        "isn't": "is not",
        "i'd": "i would",
        "let's": "let us",
        "where's": "where is",
        "how's": "how is",
        "that's": "that is",
        "we're": "we are",
        "they're": "they are",
    }
    for short, full in contractions.items():
        text = re.sub(rf"\b{re.escape(short)}\b", full, text)
    text = re.sub(r"[^\w\s]", " ", text)
    return WHITESPACE.sub(" ", text).strip()
