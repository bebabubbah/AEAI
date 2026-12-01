"""Validation of model-generated text against the Al Ramsa lexicon.

A language model can produce fluent but wrong or non-Emirati Arabic. Before any
model output reaches a learner we:

1. extract every Arabic-script word,
2. check it against the lexicon (with clitic stripping and spelling folds),
3. report unverified words so the UI can flag them, and
4. reject the output entirely if it contains any unverifiable Arabic word or
   disallowed content.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.language import arabic as ar
from app.language.lexicon import _AR_PREFIXES, Lexicon

ARABIC_WORD = re.compile(r"[؀-ۿ]+")
_COMMON_FUNCTION_WORDS = {
    ar.loose_normalize(w)
    for w in ["في", "على", "و", "يا", "او", "أو", "مع", "عن", "الى", "إلى", "ال", "بس", "كل"]
}
BANNED_PATTERNS = [
    re.compile(r"\b(as an ai language model|i am chatgpt|openai|anthropic)\b", re.I),
]


@dataclass
class ValidationReport:
    arabic_words: int = 0
    verified_words: int = 0
    unverified: list[str] = field(default_factory=list)
    accepted: bool = True
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "arabic_words": self.arabic_words,
            "verified_words": self.verified_words,
            "unverified": self.unverified[:20],
            "accepted": self.accepted,
            "reasons": self.reasons,
        }


def _known(word: str, lex: Lexicon) -> bool:
    norm = ar.loose_normalize(word)
    if not norm or norm in _COMMON_FUNCTION_WORDS:
        return True
    if lex.lookup_arabic(word) or lex.lookup_msa(word):
        return True
    if any(norm in key.split() for key in _phrase_tokens(lex)):
        return True
    for prefix, _ in _AR_PREFIXES:
        if (
            norm.startswith(prefix)
            and len(norm) - len(prefix) >= 2
            and lex.lookup_arabic(norm[len(prefix) :])
        ):
            return True
    return False


_token_cache: dict[int, set[str]] = {}


def _phrase_tokens(lex: Lexicon) -> set[str]:
    key = id(lex)
    if key not in _token_cache:
        _token_cache.clear()
        _token_cache[key] = set(lex.ar_index.keys())
    return _token_cache[key]


def validate_generated(text: str, lex: Lexicon) -> ValidationReport:
    report = ValidationReport()
    for pattern in BANNED_PATTERNS:
        if pattern.search(text):
            report.accepted = False
            report.reasons.append("disallowed_content")
    words = ARABIC_WORD.findall(text)
    report.arabic_words = len(words)
    for w in words:
        if _known(w, lex):
            report.verified_words += 1
        elif w not in report.unverified:
            report.unverified.append(w)
    # Strict policy: the model may only use Arabic that exists in the Al Ramsa lexicon.
    # Any unverifiable word (beyond single letters cited in explanations) rejects the output,
    # so invented "examples" never reach learners.
    substantive = [w for w in report.unverified if len(ar.strip_diacritics(w)) >= 2]
    if substantive:
        report.accepted = False
        report.reasons.append("unverified_arabic")
    return report
