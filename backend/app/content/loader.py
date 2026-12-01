"""Load curriculum JSON into the database.

Idempotent: entities are matched by stable keys (slugs, Arabic form + sense,
exercise keys). By default existing rows are left untouched so editorial changes
made in the admin UI are never overwritten. Pass ``update=True`` to resync rows
from the files (learner progress is preserved because rows are updated, not
recreated).

All seeded language content receives status ``awaiting_review``: it was written
by the engineering team and has NOT been verified by native Emirati speakers.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Achievement,
    Course,
    ExampleSentence,
    Exercise,
    ExerciseAnswer,
    GrammarTopic,
    Lesson,
    Level,
    RoleplayScenario,
    Unit,
    VocabularyItem,
)
from app.models.enums import AnswerKind, ContentStatus, ExerciseType

CONTENT_DIR = Path(__file__).parent
SEED_STATUS = ContentStatus.AWAITING_REVIEW.value


def en(value: Any) -> dict[str, str]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    return {"en": str(value)}


def en_list(value: Any) -> dict[str, list[str]]:
    if not value:
        return {}
    if isinstance(value, dict):
        return value
    return {"en": list(value)}


@dataclass
class SeedReport:
    created: dict[str, int] = field(default_factory=dict)
    updated: dict[str, int] = field(default_factory=dict)

    def bump(self, kind: str, created: bool) -> None:
        target = self.created if created else self.updated
        target[kind] = target.get(kind, 0) + 1


ACHIEVEMENTS = [
    (
        "first_lesson",
        "First steps",
        "Complete your first lesson.",
        "footprints",
        {"metric": "lessons_completed", "threshold": 1},
    ),
    (
        "five_lessons",
        "Finding your voice",
        "Complete five lessons.",
        "book-open",
        {"metric": "lessons_completed", "threshold": 5},
    ),
    (
        "perfect_lesson",
        "Flawless",
        "Finish a lesson with every answer right first time.",
        "sparkles",
        {"metric": "perfect_lessons", "threshold": 1},
    ),
    (
        "streak_3",
        "Three-day habit",
        "Practise three days in a row.",
        "flame",
        {"metric": "streak", "threshold": 3},
    ),
    (
        "streak_7",
        "Week of practice",
        "Practise seven days in a row.",
        "flame",
        {"metric": "streak", "threshold": 7},
    ),
    ("xp_100", "100 XP", "Earn 100 XP.", "star", {"metric": "total_xp", "threshold": 100}),
    ("xp_500", "500 XP", "Earn 500 XP.", "star", {"metric": "total_xp", "threshold": 500}),
    (
        "first_conversation",
        "First conversation",
        "Send your first message to the Al Ramsa tutor.",
        "message-circle",
        {"metric": "tutor_messages", "threshold": 1},
    ),
    (
        "first_roleplay",
        "Scene complete",
        "Finish a roleplay scenario.",
        "drama",
        {"metric": "roleplays_completed", "threshold": 1},
    ),
    (
        "writer_10",
        "Writer",
        "Submit ten writing or conversation answers.",
        "pen-line",
        {"metric": "writing_submissions", "threshold": 10},
    ),
    (
        "reviewer_20",
        "Sharp memory",
        "Answer twenty review questions correctly.",
        "repeat",
        {"metric": "review_correct", "threshold": 20},
    ),
]


class Loader:
    def __init__(self, db: Session, update: bool = False):
        self.db = db
        self.update = update
        self.report = SeedReport()
        self._vocab_cache: dict[tuple[str, str], VocabularyItem] = {}

    # ------------------------------------------------------------ helpers
    def _get_or_new(self, model: type, kind: str, **match: Any) -> tuple[Any, bool]:
        obj = self.db.scalar(select(model).filter_by(**match))
        if obj is None:
            obj = model(**match)
            self.db.add(obj)
            self.report.bump(kind, True)
            return obj, True
        if self.update:
            self.report.bump(kind, False)
        return obj, False

    # ------------------------------------------------------------ grammar
    def load_grammar(self, path: Path) -> None:
        for g in json.loads(path.read_text()):
            topic, new = self._get_or_new(GrammarTopic, "grammar_topic", slug=g["slug"])
            if new or self.update:
                topic.title = en(g["title"])
                topic.explanation = en(g["explanation"])
                topic.examples = g.get("examples", [])
                topic.level_code = g.get("level")
                topic.tags = g.get("tags", [])
                if new:
                    topic.status = SEED_STATUS
        self.db.flush()

    # ------------------------------------------------------------ vocab
    def vocab(self, v: dict[str, Any]) -> VocabularyItem:
        key = (v["ar"], v.get("sense", ""))
        if key in self._vocab_cache:
            return self._vocab_cache[key]
        item, new = self._get_or_new(
            VocabularyItem, "vocabulary", arabic=v["ar"], sense_key=v.get("sense", "")
        )
        if new or self.update:
            item.transliteration = v["tr"]
            item.transliteration_variants = v.get("trv", [])
            item.arabic_variants = v.get("arv", [])
            item.translations = en(v["en"])
            item.part_of_speech = v.get("pos")
            item.msa_equivalent = v.get("msa")
            item.usage_notes = en(v.get("note"))
            item.register = v.get("register")
            item.gender_form = v.get("gender")
            item.tags = v.get("tags", [])
            if new:
                item.status = SEED_STATUS
        self._vocab_cache[key] = item
        return item

    # ------------------------------------------------------------ course tree
    def load_course(self, course_path: Path, lesson_files: list[Path]) -> None:
        data = json.loads(course_path.read_text())
        lessons_by_slug: dict[str, dict[str, Any]] = {}
        for f in lesson_files:
            for lesson in json.loads(f.read_text()):
                lessons_by_slug[lesson["slug"]] = lesson

        c = data["course"]
        course, new = self._get_or_new(Course, "course", slug=c["slug"])
        if new or self.update:
            course.title, course.description, course.dialect = (
                en(c["title"]),
                en(c["description"]),
                c["dialect"],
            )
            course.status = ContentStatus.PUBLISHED.value  # structural container, no language claims
        self.db.flush()

        for li, lv in enumerate(data["levels"]):
            level, new = self._get_or_new(Level, "level", course_id=course.id, code=lv["code"])
            if new or self.update:
                level.title = en(lv["title"])
                level.description = en(lv["description"])
                level.outcomes = en_list(lv["outcomes"])
                level.cefr_inspired = lv.get("cefr_inspired")
                level.position = li
                level.status = ContentStatus.PUBLISHED.value
            self.db.flush()
            for ui, u in enumerate(lv["units"]):
                unit, new = self._get_or_new(Unit, "unit", slug=u["slug"])
                if new or self.update:
                    unit.level_id = level.id
                    unit.title, unit.description = en(u["title"]), en(u.get("description"))
                    unit.position = ui
                    unit.status = ContentStatus.PUBLISHED.value
                self.db.flush()
                for pos, slug in enumerate(u["lessons"]):
                    if slug not in lessons_by_slug:
                        raise ValueError(f"Lesson file missing for slug {slug!r}")
                    self.load_lesson(unit, pos, lessons_by_slug[slug])

    def load_lesson(self, unit: Unit, position: int, spec: dict[str, Any]) -> None:
        lesson, new = self._get_or_new(Lesson, "lesson", slug=spec["slug"])
        if not (new or self.update):
            return
        lesson.unit_id = unit.id
        lesson.title = en(spec["title"])
        lesson.description = en(spec.get("description"))
        lesson.objectives = en_list(spec.get("objectives"))
        lesson.notes = en(spec.get("notes"))
        lesson.difficulty = spec.get("difficulty", 1)
        lesson.estimated_minutes = spec.get("minutes", 5)
        lesson.xp_reward = spec.get("xp", 20)
        lesson.is_free = spec.get("free", True)
        lesson.position = position
        if new:
            lesson.status = SEED_STATUS

        vocab_items = [self.vocab(v) for v in spec.get("vocabulary", [])]
        self.db.flush()
        lesson.vocabulary = vocab_items
        lesson.grammar_topics = [
            t
            for slug in spec.get("grammar", [])
            if (t := self.db.scalar(select(GrammarTopic).filter_by(slug=slug)))
        ]
        self.db.flush()
        self._load_examples(lesson, spec.get("examples", []))
        exercises = list(spec.get("exercises", []))
        for idx, ex in enumerate(exercises):
            self._upsert_exercise(lesson, f"{lesson.slug}:{idx}", idx, ex)
        gen = generate_exercises(spec, vocab_items)
        for gi, (gkey, ex) in enumerate(gen):
            self._upsert_exercise(lesson, f"{lesson.slug}:gen:{gkey}", len(exercises) + gi, ex)
        self.db.flush()

    def _load_examples(self, lesson: Lesson, examples: list[dict[str, Any]]) -> None:
        existing = {e.position: e for e in lesson.examples}
        for pos, e in enumerate(examples):
            row = existing.get(pos)
            created = row is None
            if row is None:
                row = ExampleSentence(lesson=lesson, position=pos, status=SEED_STATUS)
                self.db.add(row)
            row.arabic, row.transliteration = e["ar"], e["tr"]
            row.translations, row.speaker, row.notes = en(e["en"]), e.get("sp"), en(e.get("note"))
            self.report.bump("example", created)

    def _upsert_exercise(self, lesson: Lesson, key: str, position: int, spec: dict[str, Any]) -> None:
        etype = ExerciseType(spec["type"])  # validates the type
        ex, new = self._get_or_new(Exercise, "exercise", key=key)
        ex.lesson_id = lesson.id
        ex.type = etype.value
        ex.instruction = en(spec.get("instruction"))
        ex.payload = spec.get("payload", {})
        ex.grading = spec.get("grading", {})
        ex.hints = en_list(spec.get("hints"))
        ex.explanation = en(spec.get("explanation"))
        ex.skill_tags = spec.get("skills", [])
        ex.difficulty = spec.get("difficulty", lesson.difficulty)
        ex.points = spec.get("points", 10)
        ex.position = position
        if new:
            ex.status = SEED_STATUS
        self.db.flush()
        for a in list(ex.answers):
            self.db.delete(a)
        self.db.flush()
        ex.answers = [
            ExerciseAnswer(
                kind=AnswerKind(a.get("kind", "canonical")).value,
                text=a["text"],
                script=a.get("script", "ar"),
                feedback=en(a.get("feedback")),
            )
            for a in spec.get("answers", [])
        ]

    # ------------------------------------------------------------ scenarios
    def load_scenarios(self, path: Path) -> None:
        def line(d: dict[str, Any] | None) -> dict[str, Any] | None:
            if not d:
                return None
            return {"arabic": d["ar"], "transliteration": d["tr"], "translations": en(d["en"])}

        for pos, s in enumerate(json.loads(path.read_text())):
            sc, new = self._get_or_new(RoleplayScenario, "scenario", slug=s["slug"])
            if not (new or self.update):
                continue
            sc.mode = s.get("mode", "roleplay")
            sc.title, sc.setting = en(s["title"]), en(s.get("setting"))
            sc.tutor_role, sc.learner_goal = en(s.get("tutor_role")), en(s.get("learner_goal"))
            sc.cultural_notes = en(s.get("cultural_notes") or None)
            sc.level_code = s["level"]
            sc.position = pos
            sc.steps = [
                {
                    "tutor": line(st["tutor"]),
                    "expected": [
                        {"patterns": e["patterns"], "reply": line(e.get("reply"))}
                        for e in st.get("expected", [])
                    ],
                    "hint": en(st.get("hint")),
                    "model_answer": line(st.get("model")),
                }
                for st in s["steps"]
            ]
            if new:
                sc.status = SEED_STATUS
        self.db.flush()

    # ------------------------------------------------------------ achievements
    def load_achievements(self) -> None:
        for pos, (code, title, desc, icon, criteria) in enumerate(ACHIEVEMENTS):
            a, new = self._get_or_new(Achievement, "achievement", code=code)
            if new or self.update:
                a.title, a.description, a.icon, a.criteria, a.position = (
                    en(title),
                    en(desc),
                    icon,
                    criteria,
                    pos,
                )
        self.db.flush()

    # ------------------------------------------------------------ standalone lexicons
    def load_lexicons(self, folder: Path) -> None:
        """Vocabulary not attached to a lesson (e.g. the Gahwa subset): browsable, searchable,
        and used by the tutor and writing checker."""
        for path in sorted(folder.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            for v in data.get("entries", []):
                self.vocab(v)
            self.db.flush()

    def run(self) -> SeedReport:
        cur = CONTENT_DIR / "curriculum"
        self.load_grammar(cur / "grammar.json")
        self.load_course(cur / "course.json", sorted(cur.glob("lessons_*.json")))
        self.load_lexicons(CONTENT_DIR / "lexicon")
        self.load_scenarios(CONTENT_DIR / "scenarios" / "scenarios.json")
        self.load_achievements()
        self.db.commit()
        return self.report


def load_placement() -> dict[str, Any]:
    return json.loads((CONTENT_DIR / "curriculum" / "placement.json").read_text())


# ---------------------------------------------------------------- generators


def generate_exercises(spec: dict[str, Any], vocab: list[VocabularyItem]) -> list[tuple[str, dict[str, Any]]]:
    """Deterministically derive drill exercises from a lesson's vocabulary.

    Generated items inherit the review status of the lesson content they are derived from.
    """
    kinds: list[str] = spec.get("generate", [])
    rng = random.Random(spec["slug"])  # deterministic per lesson  # noqa: S311
    singles = [v for v in vocab if len(v.arabic.split()) <= 2] or vocab
    out: list[tuple[str, dict[str, Any]]] = []
    if len(vocab) < 2:
        return out

    def gloss(v: VocabularyItem) -> str:
        return v.translations.get("en", "")

    if "matching" in kinds and len(singles) >= 3:
        pick = singles[:5]
        right = pick[:]
        rng.shuffle(right)
        out.append(
            (
                "matching",
                {
                    "type": "matching",
                    "instruction": "Match each word to its meaning.",
                    "skills": ["vocab", *pick[0].tags[:1]],
                    "payload": {
                        "generated": True,
                        "left": [
                            {"id": f"l{i}", "text": v.arabic, "latn": v.transliteration}
                            for i, v in enumerate(pick)
                        ],
                        "right": [{"id": f"r{pick.index(v)}", "text": gloss(v)} for v in right],
                    },
                    "grading": {"pairs": {f"l{i}": f"r{i}" for i in range(len(pick))}},
                    "answers": [],
                    "hints": ["Start with the words you're surest about."],
                    "explanation": "; ".join(f"{v.arabic} = {gloss(v)}" for v in pick),
                },
            )
        )

    def distractors(target: VocabularyItem, n: int = 3) -> list[VocabularyItem]:
        pool = [v for v in vocab if v.id != target.id and gloss(v) != gloss(target)]
        rng.shuffle(pool)
        return pool[:n]

    if "meaning_choice" in kinds:
        for n, target in enumerate(rng.sample(vocab, min(2, len(vocab)))):
            opts = [target, *distractors(target)]
            rng.shuffle(opts)
            ids = "abcd"
            out.append(
                (
                    f"meaning_choice:{n}",
                    {
                        "type": "multiple_choice",
                        "instruction": "Choose the meaning.",
                        "skills": ["vocab", *target.tags[:1]],
                        "payload": {
                            "generated": True,
                            "vocab_id": target.id,
                            "question": f"What does {target.arabic} ({target.transliteration}) mean?",
                            "options": [{"id": ids[i], "text": gloss(o)} for i, o in enumerate(opts)],
                        },
                        "answers": [{"text": ids[opts.index(target)], "script": "id"}],
                        "hints": [f"It's used in this lesson: {spec['title']}."],
                        "explanation": f"{target.arabic} ({target.transliteration}) = {gloss(target)}.",
                    },
                )
            )

    if "transliteration_spelling" in kinds:
        for n, target in enumerate(rng.sample(singles, min(2, len(singles)))):
            answers = [{"text": target.transliteration, "script": "latn"}] + [
                {"kind": "spelling_variant", "text": t, "script": "latn"}
                for t in target.transliteration_variants
            ]
            out.append(
                (
                    f"transliteration_spelling:{n}",
                    {
                        "type": "transliteration_spelling",
                        "instruction": "Write this in Latin letters.",
                        "skills": ["spelling:latin", *target.tags[:1]],
                        "payload": {
                            "generated": True,
                            "vocab_id": target.id,
                            "prompt": {"ar": target.arabic, "en": gloss(target)},
                        },
                        "answers": answers,
                        "hints": [
                            "Arabizi numbers are fine: 7 = ḥ, 3 = ʿ, 5 = kh.",
                            f"It starts with “{target.transliteration[:2]}”.",
                        ],
                        "explanation": f"Al Ramsa writes it {target.transliteration}. Other accepted spellings: "
                        + (", ".join(target.transliteration_variants[:3]) or "none recorded yet")
                        + ".",
                    },
                )
            )

    if "arabic_spelling" in kinds:
        for n, target in enumerate(rng.sample(singles, min(2, len(singles)))):
            answers = [{"text": target.arabic, "script": "ar"}] + [
                {"kind": "spelling_variant", "text": a, "script": "ar"} for a in target.arabic_variants
            ]
            out.append(
                (
                    f"arabic_spelling:{n}",
                    {
                        "type": "arabic_spelling",
                        "instruction": "Write this in Arabic script.",
                        "skills": ["spelling:arabic", *target.tags[:1]],
                        "payload": {
                            "generated": True,
                            "vocab_id": target.id,
                            "prompt": {"latn": target.transliteration, "en": gloss(target)},
                        },
                        "answers": answers,
                        "hints": [
                            "Use the on-screen Arabic keyboard if you need it.",
                            f"It starts with {target.arabic[0]}.",
                        ],
                        "explanation": f"{target.transliteration} is written {target.arabic}.",
                    },
                )
            )

    if "listening" in kinds and len(singles) >= 3:
        target = rng.choice(singles)
        opts = [target, *distractors(target)]
        rng.shuffle(opts)
        ids = "abcd"
        out.append(
            (
                "listening:0",
                {
                    "type": "listening",
                    "instruction": "Listen and choose what you hear.",
                    "skills": ["listening", *target.tags[:1]],
                    "payload": {
                        "generated": True,
                        "answer_format": "choice",
                        "vocab_id": target.id,
                        "audio_text": target.arabic,
                        "question": "Which word did you hear?",
                        "options": [
                            {"id": ids[i], "text": o.arabic, "latn": o.transliteration}
                            for i, o in enumerate(opts)
                        ],
                    },
                    "answers": [{"text": ids[opts.index(target)], "script": "id"}],
                    "hints": ["Replay the audio at slower speed."],
                    "explanation": f"You heard {target.arabic} ({target.transliteration}), “{gloss(target)}”.",
                },
            )
        )
    return out


def seed(db: Session, update: bool = False) -> SeedReport:
    return Loader(db, update=update).run()
