from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DB, CurrentUser
from app.core.config import get_settings
from app.language import arabic as ar
from app.language.lexicon import get_lexicon
from app.models import VocabularyItem
from app.schemas.common import AnalyzeIn, TransliterateIn
from app.services.content import visible_statuses, vocab_dict
from app.services.writing import analyze_text

router = APIRouter(prefix="/language", tags=["language"])


@router.post("/transliterate")
def transliterate(body: TransliterateIn, db: DB, _user: CurrentUser) -> dict[str, Any]:
    lex = get_lexicon(db, get_settings().preview_unreviewed_content)
    direction = body.direction
    if direction == "auto":
        direction = "ar_to_latn" if ar.detect_script(body.text) == "ar" else "latn_to_ar"
    conv = lex.arabic_to_latin(body.text) if direction == "ar_to_latn" else lex.latin_to_arabic(body.text)
    result = conv.as_dict()
    result["notice"] = (
        None
        if conv.fully_from_dictionary
        else "Some words aren't in the Al Ramsa lexicon, so they were converted with approximate rules. "
        "Arabic script doesn't write short vowels and Arabizi has no fixed standard, so treat those parts as a guess."
    )
    return result


@router.post("/analyze")
def analyze(body: AnalyzeIn, db: DB, user: CurrentUser) -> dict[str, Any]:
    lex = get_lexicon(db, get_settings().preview_unreviewed_content)
    return analyze_text(body.text, lex, user.preferences.explanation_language).as_dict()


@router.get("/vocabulary")
def vocabulary(
    db: DB, user: CurrentUser, q: str | None = None, tag: str | None = None, limit: int = 60, offset: int = 0
) -> dict[str, Any]:
    lang = user.preferences.explanation_language
    lex = get_lexicon(db, get_settings().preview_unreviewed_content)
    limit = max(1, min(limit, 2000))
    if q:
        ids = [e.id for e in lex.search(q, lang, limit=limit) if e.kind == "vocab"]
        items = [db.get(VocabularyItem, i) for i in ids]
        rows = [v for v in items if v is not None]
        total = len(rows)
    else:
        stmt = (
            select(VocabularyItem)
            .where(VocabularyItem.status.in_(visible_statuses()))
            .order_by(VocabularyItem.id)
        )
        all_rows = db.scalars(stmt).all()
        if tag:
            all_rows = [v for v in all_rows if tag in (v.tags or [])]
        total = len(all_rows)
        rows = list(all_rows[offset : offset + limit])
    tags = sorted(
        {
            t
            for v in db.scalars(select(VocabularyItem).where(VocabularyItem.status.in_(visible_statuses())))
            for t in (v.tags or [])
            if ":" not in t
        }
    )
    return {"items": [vocab_dict(v, lang) for v in rows], "total": total, "tags": tags}
