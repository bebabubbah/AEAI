"""Build a curated vocabulary subset from Gahwa, an Emirati Arabic lexicon.

Source:  Gahwa v1.1, CAMeL Lab, NYU Abu Dhabi — https://github.com/CAMeL-Lab/Gahwa
Licence: MIT (copyright 2026 New York University Abu Dhabi). See
         backend/app/content/lexicon/GAHWA_LICENSE.txt and THIRD_PARTY_NOTICES.md.

Usage (from backend/):
    uv run python ../ml/scripts/import_gahwa.py /path/to/Gahwa-v1.1.tsv --limit 1250

Selection rules (deliberately conservative, see docs/content-guide.md):
* content words only (nouns, adjectives, verbs, adverbs, interjections);
* skip spellings that, once diacritics are removed, collide with common function words
  or with MSA forms the writing checker relies on (e.g. هَلّ "appear" vs هل question word);
* skip homographs whose records disagree on part of speech;
* skip words already in the hand-written curriculum, proper nouns and offensive glosses;
* rank dialect-specific lemmas (form differs from the MSA lemma) first, then by frequency.

Every exported entry keeps its Gahwa source and Source_ID, is tagged `source:gahwa`,
and is seeded as `awaiting_review`. Transliterations are generated automatically from
Gahwa's diacritics and are marked as approximate.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import _bootstrap  # noqa: F401

from app.language import arabic as ar
from app.language.lexicon import rule_arabic_to_latin

ROOT = Path(__file__).resolve().parents[2]
CURRICULUM = ROOT / "backend/app/content/curriculum"
OUT = ROOT / "backend/app/content/lexicon/gahwa.json"

CONTENT_POS = {
    "NOUN": "nouns",
    "ADJ": "adjectives",
    "VERB": "verbs",
    "ADV": "adverbs",
    "INTERJ": "expressions",
    "ADJ_COMP": "adjectives",
}
_FUNCTION_WORD_LIST = (
    "من في على عن الى إلى ان أن إن ما لا لم لن هل ثم بعد قبل كل ولا او أو يا مع عند كان كيف كم لما حين بن ال ولم "
    "مش اذا إذا لو حتى بل قد هو هي هم انا أنا انت نحن ذلك هذا هذه التي الذي اللي علي حسن عالم لي له لك بس شو وين "
    "متى ليش منو مب ابا ابغي يبا عشان بعدين الحين"
)
FUNCTION_WORDS = set(_FUNCTION_WORD_LIST.split())
OFFENSIVE = re.compile(
    r"\b(fuck|shit|bitch|whore|prostitut|pimp|penis|vagina|genital|sexual|sex|orgasm|masturbat|rape|"
    r"porn|naked|nude|ass\b|arse|bastard|slut|homosexual|gay|lesbian|drunk|wine|alcohol|beer|pig|swine|"
    r"damn|hell\b|curse_word|insult|idiot|stupid|dumb|moron|kill|murder|suicide)",
    re.I,
)


RELIGIOUS_SKIP = re.compile(r"(shiʾism|shi'ism|quran|qur'an|prophet|creed)", re.I)


def dediac(s: str) -> str:
    return ar.strip_diacritics(s).replace("_", " ").strip()


def romanise(vocalised: str) -> str:
    words = []
    for w in vocalised.replace("_", " ").split():
        bare = ar.strip_diacritics(w)
        if bare.startswith("ال") and len(bare) > 3:
            # drop the article letters (and any marks on them), romanise the rest
            rest = w
            for _ in range(2):
                rest = rest[1:]
                while rest and ar.ARABIC_DIACRITICS.match(rest[0]):
                    rest = rest[1:]
            words.append("il-" + rule_arabic_to_latin(rest))
        else:
            words.append(rule_arabic_to_latin(w))
    return " ".join(words)


def clean_gloss(g: str, limit: int = 4) -> str:
    senses = []
    for part in g.split(";"):
        part = part.replace("_", " ").strip().rstrip(".")
        if part and part.lower() not in (s.lower() for s in senses):
            senses.append(part)
    return "; ".join(senses[:limit])


def curated_forms() -> tuple[set[str], set[str]]:
    forms, msa = set(), set()
    for f in sorted(CURRICULUM.glob("lessons_*.json")):
        for lesson in json.loads(f.read_text(encoding="utf-8")):
            for v in lesson.get("vocabulary", []):
                forms.add(ar.loose_normalize(v["ar"]))
                for a in v.get("arv", []):
                    forms.add(ar.loose_normalize(a))
                if v.get("msa"):
                    msa.add(ar.loose_normalize(v["msa"]))
    return forms, msa


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("tsv")
    ap.add_argument("--limit", type=int, default=1250)
    args = ap.parse_args()

    with open(args.tsv, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    all_forms: set[str] = set()
    for r in rows:
        all_forms.add(ar.loose_normalize(dediac(r["Entry"])))
        if r["Type"] in ("LEMMA", "PHRASE"):
            groups[dediac(r["Entry"])].append(r)

    cur_forms, cur_msa = curated_forms()
    fn_words = {ar.loose_normalize(w) for w in FUNCTION_WORDS}
    skipped: dict[str, int] = defaultdict(int)
    candidates = []
    for form, recs in groups.items():
        key = ar.loose_normalize(form)
        pos_set = {r["POS"] for r in recs}
        if not pos_set <= set(CONTENT_POS):
            skipped["non-content or mixed POS"] += 1
            continue
        if len({CONTENT_POS[p] for p in pos_set}) > 1:
            skipped["homograph with different POS"] += 1
            continue
        if len(key.replace(" ", "")) < 3 or re.search(r"[A-Za-z0-9]", form):
            skipped["too short / non-Arabic"] += 1
            continue
        if key in fn_words or key in cur_msa:
            skipped["collides with function word or curated MSA form"] += 1
            continue
        if key in cur_forms:
            skipped["already in curriculum"] += 1
            continue

        def rank(r: dict[str, str]) -> tuple[int, int]:
            src = r["Source"]
            return ("AEWiki" in src, "Gumar_Ann" in src)

        best = max(recs, key=rank)
        others = [r for r in recs if r is not best]
        gloss = clean_gloss(
            ";".join([best["English_Gloss"]] + [r["English_Gloss"].split(";")[0] for r in others])
        )
        raw = ";".join(r["English_Gloss"] for r in recs)
        if not gloss or OFFENSIVE.search(raw) or OFFENSIVE.search(gloss) or RELIGIOUS_SKIP.search(raw):
            skipped["offensive, sectarian/religious or empty gloss"] += 1
            continue
        msa = dediac(best["MSA_Lemma"])
        msa_key = ar.loose_normalize(msa)
        dialect_specific = bool(msa_key) and msa_key != key
        candidates.append(
            {
                "form": form,
                "vocalised": best["Entry"],
                "translit": romanise(best["Entry"]),
                "pos": next(iter(pos_set)),
                "gloss": gloss,
                "msa": msa if (dialect_specific and msa_key not in all_forms and len(msa_key) >= 3) else None,
                "dialect_specific": dialect_specific,
                "freq": float(best["CAMeLBERT_Freq"] or 0),
                "sources": sorted({s.strip() for r in recs for s in r["Source"].split("|")}),
                "ids": sorted({r["Source_ID"] for r in recs if r["Source_ID"] not in ("", "N/A")})[:3],
            }
        )

    candidates.sort(key=lambda c: (not c["dialect_specific"], -c["freq"], c["form"]))
    chosen, seen_gloss = [], set()
    for c in candidates:
        g = c["gloss"].lower()
        if g in seen_gloss:
            skipped["duplicate gloss"] += 1
            continue
        seen_gloss.add(g)
        chosen.append(c)
        if len(chosen) >= args.limit:
            break

    out = []
    for c in chosen:
        translit = c["translit"]
        variants = sorted({translit.replace("q", "g")} - {translit}) if "q" in translit else []
        note = "From the Gahwa Emirati Arabic lexicon (CAMeL Lab, NYU Abu Dhabi, MIT licence). Transliteration is approximate."
        if c["pos"] == "VERB":
            note += " Verbs are listed in the past-tense ‘he’ form."
        out.append(
            {
                "ar": c["form"],
                "tr": translit,
                "trv": variants,
                "en": c["gloss"],
                "pos": CONTENT_POS[c["pos"]][:-1]
                if CONTENT_POS[c["pos"]].endswith("s")
                else CONTENT_POS[c["pos"]],
                "msa": c["msa"],
                "note": note,
                "tags": ["gahwa-lexicon", CONTENT_POS[c["pos"]], "source:gahwa"]
                + (["emirati-specific"] if c["dialect_specific"] else []),
                "source_ref": {"dataset": "Gahwa v1.1", "source_ids": c["ids"], "sources": c["sources"]},
            }
        )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "_comment": "Generated by ml/scripts/import_gahwa.py from Gahwa v1.1 (CAMeL Lab, NYU Abu Dhabi, MIT licence). "
                "Seeded as awaiting_review. Do not hand-edit; re-run the script or edit entries in the admin lexicon.",
                "source": {
                    "name": "Gahwa",
                    "version": "1.1",
                    "url": "https://github.com/CAMeL-Lab/Gahwa",
                    "license": "MIT",
                },
                "entries": out,
            },
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    pos_counts: dict[str, int] = defaultdict(int)
    for e in out:
        pos_counts[e["tags"][1]] += 1
    print(
        f"candidates: {len(candidates)}  exported: {len(out)}  emirati-specific: {sum(c['dialect_specific'] for c in chosen)}"
    )
    print("by POS:", dict(pos_counts))
    print("skipped:", dict(skipped))
    print("wrote", OUT.relative_to(ROOT), file=sys.stderr)


if __name__ == "__main__":
    main()
