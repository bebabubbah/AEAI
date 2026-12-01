"""The Al Ramsa lexicon: a dictionary-first view of approved/visible curriculum language.

Transliteration between Arabic script and Latin is done in this order:

1. **Phrase / word dictionary lookup** (curriculum vocabulary + example sentences),
   matching all recorded spelling variants. High confidence, provenance attached.
2. **Clitic analysis**: common prefixes (و ب ل ف ال) around a known stem. Medium confidence.
3. **Rule-based approximation** for unknown words. Explicitly flagged as approximate,
   because unvowelled Arabic script and non-standard Arabizi cannot be converted
   reliably without a dictionary.

Results always report which method produced each segment so the UI and tutor can
distinguish verified language from guesses.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.language import arabic as ar
from app.language import latin as la
from app.models import ExampleSentence, VocabularyItem
from app.models.enums import ContentStatus

VERIFIED_STATUSES = {ContentStatus.APPROVED.value, ContentStatus.PUBLISHED.value}
MAX_PHRASE_TOKENS = 8


@dataclass
class LexEntry:
    id: int
    kind: str  # "vocab" | "sentence"
    arabic: str
    transliteration: str
    translations: dict[str, str]
    status: str
    arabic_variants: list[str] = field(default_factory=list)
    transliteration_variants: list[str] = field(default_factory=list)
    msa_equivalent: str | None = None
    part_of_speech: str | None = None
    usage_notes: dict[str, str] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    lesson_id: int | None = None

    @property
    def verified(self) -> bool:
        return self.status in VERIFIED_STATUSES

    @property
    def bulk(self) -> bool:
        """Imported reference vocabulary (not hand-written lesson content)."""
        return "source:gahwa" in self.tags

    def card(self, lang: str = "en") -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "arabic": self.arabic,
            "transliteration": self.transliteration,
            "meaning": self.translations.get(lang) or self.translations.get("en", ""),
            "msa_equivalent": self.msa_equivalent,
            "status": self.status,
            "verified": self.verified,
        }


@dataclass
class Segment:
    source: str
    output: str
    method: str  # phrase | lexicon | lexicon+clitic | rule | passthrough
    confidence: str  # high | medium | low
    entry_id: int | None = None
    entry_status: str | None = None
    alternatives: list[str] = field(default_factory=list)


@dataclass
class Conversion:
    direction: str
    input: str
    output: str
    segments: list[Segment]

    @property
    def fully_from_dictionary(self) -> bool:
        return all(s.method in {"phrase", "lexicon", "passthrough"} for s in self.segments)

    def as_dict(self) -> dict[str, Any]:
        return {
            "direction": self.direction,
            "input": self.input,
            "output": self.output,
            "fully_from_dictionary": self.fully_from_dictionary,
            "segments": [s.__dict__ for s in self.segments],
        }


# ---------------------------------------------------------------- rule tables

_AR_TO_LATIN = {
    "ا": "ā", "ب": "b", "ت": "t", "ث": "th", "ج": "j", "ح": "ḥ", "خ": "kh", "د": "d", "ذ": "dh",
    "ر": "r", "ز": "z", "س": "s", "ش": "sh", "ص": "ṣ", "ض": "ḍ", "ط": "ṭ", "ظ": "ẓ", "ع": "ʿ",
    "غ": "gh", "ف": "f", "ق": "q", "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "ة": "a",
    "ى": "a", "ء": "ʾ", "أ": "ʾa", "إ": "ʾi", "آ": "ʾā", "ؤ": "ʾ", "ئ": "ʾ", "چ": "ch", "گ": "g",
    "ڤ": "v", "پ": "p",
}  # fmt: skip
_HARAKAT = {"َ": "a", "ِ": "i", "ُ": "u", "ْ": "", "ً": "an", "ٍ": "in", "ٌ": "un"}
_SHADDA = "ّ"
_SUN_LETTERS = set("تثدذرزسشصضطظلن")

_LATIN_TO_AR: list[tuple[str, str]] = [
    ("sh", "ش"), ("kh", "خ"), ("gh", "غ"), ("th", "ث"), ("dh", "ذ"), ("ch", "چ"),
    ("aa", "ا"), ("ee", "ي"), ("ii", "ي"), ("oo", "و"), ("uu", "و"), ("ou", "و"), ("ai", "ي"), ("ay", "ي"),
    ("7", "ح"), ("3", "ع"), ("2", "ء"), ("5", "خ"), ("6", "ط"), ("9", "ص"), ("8", "غ"),
    ("b", "ب"), ("t", "ت"), ("j", "ج"), ("h", "ه"), ("d", "د"), ("r", "ر"), ("z", "ز"), ("s", "س"),
    ("f", "ف"), ("q", "ق"), ("g", "ق"), ("k", "ك"), ("l", "ل"), ("m", "م"), ("n", "ن"), ("w", "و"),
    ("y", "ي"), ("v", "ڤ"), ("p", "پ"),
]  # fmt: skip

_AR_PREFIXES = [("وال", "w-il-"), ("بال", "bil-"), ("فال", "fil-"), ("لل", "lil-"), ("ال", "il-"),
                ("و", "w-"), ("ب", "b-"), ("ف", "f-"), ("ل", "l-")]  # fmt: skip
_LEADING_CONSONANT = re.compile(r"^(sh|th|dh|kh|gh|ch|[bcdfghjklmnpqrstvwxyzḥṣṭḍẓ])", re.I)


def rule_arabic_to_latin(word: str) -> str:
    """Approximate romanisation. Uses short-vowel marks when present; without them
    (normal Arabic writing) vowels are guessed only from ا و ي, so results are rough."""
    text = word if ar.ARABIC_DIACRITICS.search(word) else ar.strict_normalize(word)
    text = text.replace(ar.TATWEEL, "")
    # Put shadda before the vowel mark so "consonant + shadda + vowel" is handled uniformly.
    text = re.sub(f"([{''.join(_HARAKAT)}]){_SHADDA}", rf"{_SHADDA}\1", text)
    vowelled = bool(ar.ARABIC_DIACRITICS.search(word))
    out: list[str] = []
    last_vowel = ""  # short vowel just written ("a", "i", "u") or ""
    for i, ch in enumerate(text):
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if last_vowel == "skip-next" and ch in _HARAKAT:
            last_vowel = ""
            continue
        if ch in _HARAKAT:
            v = _HARAKAT[ch]
            if not out:  # vowel on a word-initial alef already handled
                continue
            out.append(v)
            last_vowel = v
            continue
        if ch == _SHADDA:
            if out:
                out.append(out[-1])  # geminate the consonant
            continue
        if ch == "ا" or ch == "ى":
            if i == 0 or not out:
                vowel = _HARAKAT.get(nxt, "a")
                out.append(vowel or "a")
                last_vowel = "skip-next"
                continue
            if last_vowel == "a":
                out[-1] = "ā"
            else:
                out.append("ā" if ch == "ا" else "a")
            last_vowel = ""
            continue
        if ch in "وي":
            long_v, cons = ("ū", "w") if ch == "و" else ("ī", "y")
            short = "u" if ch == "و" else "i"
            consonantal = (
                i == 0
                or bool(out and out[-1] == "ā")
                or (bool(nxt) and (nxt in _HARAKAT or nxt == _SHADDA or nxt in "اةى"))
            )
            if not consonantal and last_vowel == short:
                out[-1] = long_v
            elif not consonantal and last_vowel in ("", "skip-next") and out:
                out.append(long_v)
            else:
                out.append(cons)
            last_vowel = ""
            continue
        mapped = _AR_TO_LATIN.get(ch)
        if vowelled and ch in "أإؤئء":
            mapped = "ʾ"  # the vowel comes from the diacritic, not the hamza seat
        if mapped is None:
            if ar.ARABIC_DIACRITICS.match(ch):
                continue
            mapped = ch
        if ch == "ة" and last_vowel == "a":
            last_vowel = ""
            continue  # fatha + taa marbuta → single "a"
        out.append(mapped)
        last_vowel = ""
    result = "".join(out)
    return result.replace("aā", "ā").replace("ʾaa", "ʾā")


def rule_latin_to_arabic(word: str) -> str:
    w = la._arabizi(word).lower()
    w = re.sub(r"[^a-z0-9]", "", w)
    out: list[str] = []
    i = 0
    while i < len(w):
        if i == 0 and w[0] in "aeiou":
            out.append("ا" if w[0] == "a" else ("إ" if w[0] in "ie" else "أ"))
            i += 1
            continue
        for src, dst in _LATIN_TO_AR:
            if w.startswith(src, i):
                out.append(dst)
                i += len(src)
                break
        else:
            # single short vowels are not written in Arabic script; final -a often ة/ا
            if w[i] == "a" and i == len(w) - 1:
                out.append("ة")
            i += 1
    return "".join(out)


_TRAILING_PUNCT = ".!?؟،,;:"


def _match_punctuation(output: str, source: str) -> str:
    """Sentence entries carry punctuation; only keep it if the learner typed some too."""
    if source.rstrip()[-1:] in _TRAILING_PUNCT:
        return output
    return output.rstrip(_TRAILING_PUNCT).rstrip()


# ---------------------------------------------------------------- lexicon


class Lexicon:
    def __init__(self, entries: list[LexEntry]):
        self.entries = entries
        self.by_id: dict[tuple[str, int], LexEntry] = {(e.kind, e.id): e for e in entries}
        self.ar_index: dict[str, list[LexEntry]] = {}
        self.skel_index: dict[str, list[LexEntry]] = {}
        self.plain_index: dict[str, list[LexEntry]] = {}
        self.compact_index: dict[str, list[LexEntry]] = {}
        self.msa_index: dict[str, list[LexEntry]] = {}
        self.max_ar_tokens = 1
        self.max_latin_tokens = 1
        for e in entries:
            for form in [e.arabic, *e.arabic_variants]:
                key = ar.loose_normalize(form)
                if key:
                    self.ar_index.setdefault(key, []).append(e)
                    self.max_ar_tokens = max(self.max_ar_tokens, min(MAX_PHRASE_TOKENS, len(key.split())))
            for form in [e.transliteration, *e.transliteration_variants]:
                skel = la.skeleton(form)
                if skel:
                    self.skel_index.setdefault(skel, []).append(e)
                    self.plain_index.setdefault(la.plain_normalize(form), []).append(e)
                    self.compact_index.setdefault(la.compact_skeleton(form), []).append(e)
                    self.max_latin_tokens = max(
                        self.max_latin_tokens, min(MAX_PHRASE_TOKENS, len(skel.split()))
                    )
            if e.msa_equivalent:
                self.msa_index.setdefault(ar.loose_normalize(e.msa_equivalent), []).append(e)

    # -- lookups ---------------------------------------------------------
    @staticmethod
    def _prefer(cands: list[LexEntry]) -> LexEntry:
        return sorted(cands, key=lambda e: (not e.verified, e.bulk, e.kind != "vocab", e.id))[0]

    def lookup_arabic(self, text: str) -> LexEntry | None:
        cands = self.ar_index.get(ar.loose_normalize(text))
        return self._prefer(cands) if cands else None

    def lookup_latin(self, text: str) -> LexEntry | None:
        cands = (
            self.plain_index.get(la.plain_normalize(text))
            or self.skel_index.get(la.skeleton(text))
            or self.compact_index.get(la.compact_skeleton(text))
        )
        return self._prefer(cands) if cands else None

    def lookup_msa(self, text: str) -> list[LexEntry]:
        return self.msa_index.get(ar.loose_normalize(text), [])

    def nearest_arabic(self, word: str, limit: int = 3) -> list[LexEntry]:
        key = ar.loose_normalize(word)
        scored = []
        for form, entries in self.ar_index.items():
            if " " in form or all(e.bulk for e in entries):
                continue
            if ar.is_near_miss(key, form):
                scored.append((ar.levenshtein(key, form), entries[0]))
        scored.sort(key=lambda x: x[0])
        return [e for _, e in scored[:limit]]

    def nearest_latin(self, word: str, limit: int = 3) -> list[LexEntry]:
        key = la.skeleton(word)
        scored = []
        for form, entries in self.skel_index.items():
            if " " in form or all(e.bulk for e in entries):
                continue
            if ar.is_near_miss(key, form):
                scored.append((ar.levenshtein(key, form), entries[0]))
        scored.sort(key=lambda x: x[0])
        return [e for _, e in scored[:limit]]

    def search(self, query: str, lang: str = "en", limit: int = 8) -> list[LexEntry]:
        """Simple ranked retrieval across Arabic, Latin and gloss fields."""
        q = query.strip()
        if not q:
            return []
        script = ar.detect_script(q)
        results: list[tuple[float, LexEntry]] = []
        if script == "ar":
            qn = ar.loose_normalize(q)
            qtokens = set(qn.split())
            for e in self.entries:
                forms = [ar.loose_normalize(f) for f in [e.arabic, *e.arabic_variants]]
                if qn in forms:
                    score = 10.0
                else:
                    overlap = max((len(qtokens & set(f.split())) for f in forms), default=0)
                    score = overlap * 2.0 + (1.0 if any(qn in f for f in forms) else 0.0)
                if score > 0:
                    results.append((score + (0.5 if e.kind == "vocab" else 0) - (1.0 if e.bulk else 0), e))
        else:
            qs = la.skeleton(q)
            qwords = set(la.english_normalize(q).split()) - _STOPWORDS
            for e in self.entries:
                score = 0.0
                skels = [la.skeleton(f) for f in [e.transliteration, *e.transliteration_variants]]
                if qs in skels:
                    score += 10.0
                gloss = la.english_normalize(e.translations.get(lang) or e.translations.get("en", ""))
                gwords = set(gloss.split()) - _STOPWORDS
                if gloss == la.english_normalize(q):
                    score += 8.0
                if qwords and gwords:
                    overlap = len(qwords & gwords)
                    score += overlap * 3.0 / (1 + abs(len(gwords) - overlap) * 0.5)
                if score > 0:
                    results.append((score + (0.5 if e.kind == "vocab" else 0) - (1.0 if e.bulk else 0), e))
        results.sort(key=lambda x: -x[0])
        return [e for _, e in results[:limit]]

    # -- conversion ------------------------------------------------------
    def arabic_to_latin(self, text: str) -> Conversion:
        words = [w for w in re.split(r"\s+", text.strip()) if w]
        segments: list[Segment] = []
        i = 0
        while i < len(words):
            matched = False
            for n in range(min(self.max_ar_tokens, len(words) - i), 0, -1):
                chunk = " ".join(words[i : i + n])
                if not ar.strict_normalize(chunk):
                    continue
                entry = self.lookup_arabic(chunk)
                if entry:
                    segments.append(
                        Segment(
                            chunk,
                            _match_punctuation(entry.transliteration, chunk),
                            "phrase" if n > 1 else "lexicon",
                            "high",
                            entry.id,
                            entry.status,
                            entry.transliteration_variants[:3],
                        )
                    )
                    i += n
                    matched = True
                    break
            if matched:
                continue
            word = words[i]
            if not ar.strict_normalize(word) or not ar.is_arabic_text(word):
                segments.append(Segment(word, word, "passthrough", "high"))
            else:
                segments.append(self._arabic_word_with_clitics(word))
            i += 1
        output = " ".join(s.output for s in segments)
        return Conversion("ar_to_latn", text, output, segments)

    def _arabic_word_with_clitics(self, word: str) -> Segment:
        bare = ar.strict_normalize(word)
        for prefix, latin_prefix in _AR_PREFIXES:
            if bare.startswith(prefix) and len(bare) - len(prefix) >= 2:
                stem = bare[len(prefix) :]
                entry = self.lookup_arabic(stem)
                if entry:
                    translit = entry.transliteration
                    lp = latin_prefix
                    if lp.endswith("il-") and stem[0] in _SUN_LETTERS:
                        m = _LEADING_CONSONANT.match(translit)
                        if m:
                            lp = lp[:-3] + "i" + m.group(1).lower() + "-"
                    return Segment(word, lp + translit, "lexicon+clitic", "medium", entry.id, entry.status)
        return Segment(word, rule_arabic_to_latin(word), "rule", "low")

    def latin_to_arabic(self, text: str) -> Conversion:
        words = [w for w in re.split(r"\s+", text.strip()) if w]
        segments: list[Segment] = []
        i = 0
        while i < len(words):
            matched = False
            for n in range(min(self.max_latin_tokens, len(words) - i), 0, -1):
                chunk = " ".join(words[i : i + n])
                if not la.plain_normalize(chunk):
                    continue
                entry = self.lookup_latin(chunk)
                if entry:
                    segments.append(
                        Segment(
                            chunk,
                            _match_punctuation(entry.arabic, chunk),
                            "phrase" if n > 1 else "lexicon",
                            "high",
                            entry.id,
                            entry.status,
                            entry.arabic_variants[:3],
                        )
                    )
                    i += n
                    matched = True
                    break
            if matched:
                continue
            word = words[i]
            if not la.plain_normalize(word) or ar.is_arabic_text(word):
                segments.append(Segment(word, word, "passthrough", "high"))
            else:
                segments.append(Segment(word, rule_latin_to_arabic(word), "rule", "low"))
            i += 1
        return Conversion("latn_to_ar", text, " ".join(s.output for s in segments), segments)


_STOPWORDS = {"a", "an", "the", "to", "of", "is", "are", "how", "do", "i", "say", "in", "what", "you",
              "does", "mean", "emirati", "arabic", "word", "for"}  # fmt: skip


# ---------------------------------------------------------------- loading + cache

_cache_lock = threading.Lock()
_cache: tuple[tuple[Any, ...], Lexicon] | None = None


def visible_statuses(include_unreviewed: bool) -> list[str]:
    statuses = [ContentStatus.PUBLISHED.value, ContentStatus.APPROVED.value]
    if include_unreviewed:
        statuses.append(ContentStatus.AWAITING_REVIEW.value)
    return statuses


def build_lexicon(db: Session, include_unreviewed: bool) -> Lexicon:
    statuses = visible_statuses(include_unreviewed)
    entries: list[LexEntry] = []
    for v in db.scalars(select(VocabularyItem).where(VocabularyItem.status.in_(statuses))):
        entries.append(
            LexEntry(
                id=v.id,
                kind="vocab",
                arabic=v.arabic,
                transliteration=v.transliteration,
                translations=v.translations,
                status=v.status,
                arabic_variants=list(v.arabic_variants or []),
                transliteration_variants=list(v.transliteration_variants or []),
                msa_equivalent=v.msa_equivalent,
                part_of_speech=v.part_of_speech,
                usage_notes=v.usage_notes or {},
                tags=list(v.tags or []),
            )
        )
    for s in db.scalars(select(ExampleSentence).where(ExampleSentence.status.in_(statuses))):
        entries.append(
            LexEntry(
                id=s.id,
                kind="sentence",
                arabic=s.arabic,
                transliteration=s.transliteration,
                translations=s.translations,
                status=s.status,
                usage_notes=s.notes or {},
                lesson_id=s.lesson_id,
            )
        )
    return Lexicon(entries)


def get_lexicon(db: Session, include_unreviewed: bool) -> Lexicon:
    """Return a cached lexicon, rebuilt automatically whenever vocabulary or examples change."""
    global _cache
    stamp = (
        include_unreviewed,
        *db.execute(select(func.count(VocabularyItem.id), func.max(VocabularyItem.updated_at))).one(),
        *db.execute(select(func.count(ExampleSentence.id), func.max(ExampleSentence.updated_at))).one(),
    )
    with _cache_lock:
        if _cache and _cache[0] == stamp:
            return _cache[1]
    lex = build_lexicon(db, include_unreviewed)
    with _cache_lock:
        _cache = (stamp, lex)
    return lex


def invalidate_cache() -> None:
    global _cache
    with _cache_lock:
        _cache = None
