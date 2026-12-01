"""Lexicon-grounded writing analysis.

For each word or phrase in a learner's text the analyser decides one of:

* ``ok``: matches the Al Ramsa lexicon exactly.
* ``spelling_variant``: an accepted alternative spelling (not an error).
* ``msa``: Modern Standard Arabic where Emirati speakers usually use a dialect form (suggestion).
* ``misspelled``: close to a known word; probably a typo (error).
* ``unverified``: not in the lexicon. Al Ramsa cannot confirm it either way and says so,
  rather than guessing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.language import arabic as ar
from app.language import latin as la
from app.language.lexicon import _AR_PREFIXES, LexEntry, Lexicon


@dataclass
class Analysis:
    script: str
    tokens: list[dict[str, Any]] = field(default_factory=list)
    issues: list[dict[str, Any]] = field(default_factory=list)
    natural_alternative: dict[str, Any] | None = None
    known_ratio: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "script": self.script,
            "tokens": self.tokens,
            "issues": self.issues,
            "natural_alternative": self.natural_alternative,
            "known_ratio": round(self.known_ratio, 3),
        }


def _gloss(e: LexEntry, lang: str) -> str:
    return e.translations.get(lang) or e.translations.get("en", "")


def analyze_text(text: str, lexicon: Lexicon, lang: str = "en") -> Analysis:
    script = ar.detect_script(text)
    analysis = Analysis(script=script)
    if script == "none":
        return analysis
    words = [w for w in re.split(r"\s+", text.strip()) if w]
    norm = ar.strict_normalize if script == "ar" else la.plain_normalize
    words = [w for w in words if norm(w)]
    i = 0
    known = 0
    while i < len(words):
        consumed, token = _analyse_at(words, i, script, lexicon, lang)
        analysis.tokens.append(token)
        if token["status"] in ("ok", "spelling_variant", "clitic"):
            known += consumed
        if token.get("issue"):
            analysis.issues.append(token["issue"])
        i += consumed
    analysis.known_ratio = known / len(words) if words else 0.0
    analysis.natural_alternative = _natural_alternative(text, script, lexicon, lang)
    return analysis


def _analyse_at(words: list[str], i: int, script: str, lex: Lexicon, lang: str) -> tuple[int, dict[str, Any]]:
    max_n = lex.max_ar_tokens if script == "ar" else lex.max_latin_tokens
    # 1. dictionary phrases / words
    for n in range(min(max_n, len(words) - i), 0, -1):
        chunk = " ".join(words[i : i + n])
        entry = lex.lookup_arabic(chunk) if script == "ar" else lex.lookup_latin(chunk)
        if entry is None:
            continue
        status, note = _spelling_status(chunk, entry, script)
        token: dict[str, Any] = {"text": chunk, "status": status, "entry": entry.card(lang)}
        if status == "spelling_variant":
            token["issue"] = {
                "type": "spelling_variant",
                "severity": "info",
                "text": chunk,
                "suggestion": entry.arabic if script == "ar" else entry.transliteration,
                "message": note,
            }
        return n, token
    # 2. MSA forms that have a common Emirati equivalent
    if script == "ar":
        for n in range(min(4, len(words) - i), 0, -1):
            chunk = " ".join(words[i : i + n])
            msa_hits = lex.lookup_msa(chunk)
            if msa_hits:
                e = msa_hits[0]
                return n, {
                    "text": chunk,
                    "status": "msa",
                    "entry": e.card(lang),
                    "issue": {
                        "type": "msa",
                        "severity": "suggestion",
                        "text": chunk,
                        "suggestion": e.arabic,
                        "message": f"“{chunk}” is Modern Standard Arabic. In everyday Emirati Arabic people usually "
                        f"say {e.arabic} ({e.transliteration}, “{_gloss(e, lang)}”).",
                    },
                }
    word = words[i]
    # 3a. Latin clitics written with a hyphen: w-ukht (and a sister), b-il-bēt, il-yōm …
    if script == "latn":
        m = _LATIN_CLITIC.match(word)
        if m:
            stem = m.group("stem").rstrip(".,!?;:")
            stem_entry = lex.lookup_latin(stem) or lex.lookup_latin(_LATIN_ARTICLE.sub("", stem))
            if stem_entry:
                return 1, {
                    "text": word,
                    "status": "clitic",
                    "prefix": m.group("prefix"),
                    "entry": stem_entry.card(lang),
                }
    # 3b. clitic + known stem (Arabic)
    if script == "ar":
        bare = ar.strict_normalize(word)
        for prefix, _ in _AR_PREFIXES:
            if bare.startswith(prefix) and len(bare) - len(prefix) >= 2:
                stem_entry = lex.lookup_arabic(bare[len(prefix) :])
                if stem_entry:
                    return 1, {
                        "text": word,
                        "status": "clitic",
                        "prefix": prefix,
                        "entry": stem_entry.card(lang),
                    }
    # 4. probable names: the word after "my name is", or a capitalised Latin word mid-sentence.
    if _looks_like_name(words, i, script):
        return 1, {
            "text": word,
            "status": "unverified",
            "issue": {
                "type": "unverified",
                "severity": "unverified",
                "text": word,
                "suggestion": None,
                "message": f"“{word}” looks like a name, so it isn't checked.",
            },
        }
    # 5. near misses → probable misspelling
    near = lex.nearest_arabic(word) if script == "ar" else lex.nearest_latin(word)
    if near:
        best = near[0]
        suggestion = best.arabic if script == "ar" else best.transliteration
        return 1, {
            "text": word,
            "status": "misspelled",
            "suggestions": [e.card(lang) for e in near],
            "issue": {
                "type": "spelling",
                "severity": "error",
                "text": word,
                "suggestion": suggestion,
                "message": f"“{word}” looks like a misspelling of {suggestion} (“{_gloss(best, lang)}”).",
            },
        }
    # 6. unknown: be honest
    return 1, {
        "text": word,
        "status": "unverified",
        "issue": {
            "type": "unverified",
            "severity": "unverified",
            "text": word,
            "suggestion": None,
            "message": f"“{word}” isn't in the Al Ramsa lexicon yet, so it can't be verified. It may be correct.",
        },
    }


_LATIN_CLITIC = re.compile(
    r"^(?P<prefix>(?:wa|w|bi|b|li|l|fi|f)-(?:(?:il|al|el)-)?|(?:il|al|el)-)(?P<stem>.+)$", re.I
)
_LATIN_ARTICLE = re.compile(r"^(?:il|al|el)-", re.I)

_NAME_INTRO = {"اسمي", "ismi", "esmi", "ismy"}


def _looks_like_name(words: list[str], i: int, script: str) -> bool:
    prev = words[i - 1] if i > 0 else ""
    prev_key = ar.strict_normalize(prev) if script == "ar" else la.plain_normalize(prev)
    if prev_key in _NAME_INTRO:
        return True
    word = words[i]
    return script == "latn" and i > 0 and word[:1].isupper() and not prev.rstrip().endswith((".", "!", "?"))


def _spelling_status(chunk: str, entry: LexEntry, script: str) -> tuple[str, str]:
    if script == "ar":
        if ar.strict_normalize(chunk) == ar.strict_normalize(entry.arabic):
            return "ok", ""
        if any(ar.strict_normalize(chunk) == ar.strict_normalize(v) for v in entry.arabic_variants):
            return "spelling_variant", f"“{chunk}” is an accepted spelling of {entry.arabic}."
        reasons = ar.fold_reasons(ar.strict_normalize(chunk), ar.strict_normalize(entry.arabic))
        msg = " ".join(ar.FOLD_EXPLANATIONS[r] for r in reasons if r in ar.FOLD_EXPLANATIONS)
        return "spelling_variant", msg or f"Accepted spelling variant of {entry.arabic}."
    if la.plain_normalize(chunk) == la.plain_normalize(entry.transliteration):
        return "ok", ""
    msg = f"“{chunk}” is an accepted Latin spelling of {entry.transliteration}."
    if la.uses_arabizi_digits(chunk):
        msg += " Arabizi numerals are fine."
    return "spelling_variant", msg


def _natural_alternative(text: str, script: str, lex: Lexicon, lang: str) -> dict[str, Any] | None:
    """Suggest the closest curriculum sentence when it is clearly the same idea."""
    q = set(ar.loose_normalize(text).split()) if script == "ar" else set(la.skeleton(text).split())
    if len(q) < 2:
        return None
    best: tuple[float, LexEntry] | None = None
    for e in lex.entries:
        if e.kind != "sentence":
            continue
        forms = [ar.loose_normalize(e.arabic)] if script == "ar" else [la.skeleton(e.transliteration)]
        s = set(forms[0].split())
        if not s:
            continue
        jaccard = len(q & s) / len(q | s)
        if best is None or jaccard > best[0]:
            best = (jaccard, e)
    if best and best[0] >= 0.5:
        same = (
            (ar.loose_normalize(text) == ar.loose_normalize(best[1].arabic))
            if script == "ar"
            else (la.skeleton(text) == la.skeleton(best[1].transliteration))
        )
        if same:
            return None
        return {**best[1].card(lang), "similarity": round(best[0], 2)}
    return None
