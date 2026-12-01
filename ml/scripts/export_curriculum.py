"""Export curriculum language data to JSONL training/eval records with provenance."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime

import _bootstrap  # noqa: F401
from sqlalchemy import select

from app.core.db import session_factory
from app.models import ExampleSentence, VocabularyItem

REVIEWED = {"approved", "published"}


def records(include_unreviewed: bool):
    now = datetime.now(UTC).isoformat()
    with session_factory()() as db:
        for v in db.scalars(select(VocabularyItem)):
            if v.status not in REVIEWED and not (include_unreviewed and v.status == "awaiting_review"):
                continue
            prov = {
                "source": "aeai-curriculum",
                "source_ref": f"vocabulary_items:{v.id}",
                "license": "AEAI proprietary",
                "author": "aeai-content-team",
                "consent": True,
                "exported_at": now,
            }
            base = {"dialect": "emirati", "review_status": v.status, "provenance": prov}
            yield {
                "id": f"vocab:{v.id}:en2em",
                "task": "translate_en_to_emirati",
                "input": v.translations.get("en", ""),
                "output": v.arabic,
                "alternatives": v.arabic_variants,
                "script": "ar",
                **base,
            }
            yield {
                "id": f"vocab:{v.id}:ar2latn",
                "task": "transliterate_ar_to_latn",
                "input": v.arabic,
                "output": v.transliteration,
                "alternatives": v.transliteration_variants,
                "script": "mixed",
                **base,
            }
            if v.msa_equivalent:
                yield {
                    "id": f"vocab:{v.id}:msa",
                    "task": "msa_to_emirati",
                    "input": v.msa_equivalent,
                    "output": v.arabic,
                    "alternatives": [],
                    "script": "ar",
                    **base,
                }
        for s in db.scalars(select(ExampleSentence)):
            if s.status not in REVIEWED and not (include_unreviewed and s.status == "awaiting_review"):
                continue
            prov = {
                "source": "aeai-curriculum",
                "source_ref": f"example_sentences:{s.id}",
                "license": "AEAI proprietary",
                "author": "aeai-content-team",
                "consent": True,
                "exported_at": now,
            }
            base = {"dialect": "emirati", "review_status": s.status, "provenance": prov}
            yield {
                "id": f"sentence:{s.id}:em2en",
                "task": "translate_emirati_to_en",
                "input": s.arabic,
                "output": s.translations.get("en", ""),
                "alternatives": [],
                "script": "ar",
                **base,
            }
            yield {
                "id": f"sentence:{s.id}:ar2latn",
                "task": "transliterate_ar_to_latn",
                "input": s.arabic,
                "output": s.transliteration,
                "alternatives": [],
                "script": "mixed",
                **base,
            }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument(
        "--include-unreviewed",
        action="store_true",
        help="Include content awaiting native-speaker review (experiments only, never for release models)",
    )
    args = ap.parse_args()
    n = 0
    with open(args.out, "w", encoding="utf-8") as f:
        for r in records(args.include_unreviewed):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    print(
        f"Wrote {n} records to {args.out}"
        + (" (INCLUDES UNREVIEWED CONTENT)" if args.include_unreviewed else "")
    )


if __name__ == "__main__":
    main()
