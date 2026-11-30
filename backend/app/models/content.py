"""Curriculum content models.

Every language-bearing entity carries a `status` (editorial workflow) so that
unverified Emirati Arabic is never mistaken for native-speaker approved content.
Translations are stored as `{language_code: text}` maps so explanation languages
can be added without schema changes.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import JSON, Boolean, Column, ForeignKey, Integer, String, Table, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, TimestampMixin
from app.models.enums import ContentStatus

JSONType = JSON().with_variant(JSONB(), "postgresql")


def _status_column() -> Mapped[str]:
    return mapped_column(String(24), default=ContentStatus.DRAFT.value, nullable=False, index=True)


class Course(TimestampMixin, Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    title: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    description: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    dialect: Mapped[str] = mapped_column(String(32), default="emirati", nullable=False)
    status: Mapped[str] = _status_column()
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    levels: Mapped[list[Level]] = relationship(
        back_populates="course", order_by="Level.position", cascade="all, delete-orphan"
    )


class Level(TimestampMixin, Base):
    __tablename__ = "levels"
    __table_args__ = (UniqueConstraint("course_id", "code", name="uq_levels_course_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    description: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    # Emirati-specific can-do statements, e.g. {"en": ["Greet people ...", ...]}
    outcomes: Mapped[dict[str, list[str]]] = mapped_column(JSONType, default=dict, nullable=False)
    cefr_inspired: Mapped[str | None] = mapped_column(String(8))  # informal reference only, e.g. "A1"
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = _status_column()

    course: Mapped[Course] = relationship(back_populates="levels")
    units: Mapped[list[Unit]] = relationship(
        back_populates="level", order_by="Unit.position", cascade="all, delete-orphan"
    )


class Unit(TimestampMixin, Base):
    __tablename__ = "units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("levels.id", ondelete="CASCADE"), index=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    title: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    description: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = _status_column()

    level: Mapped[Level] = relationship(back_populates="units")
    lessons: Mapped[list[Lesson]] = relationship(
        back_populates="unit", order_by="Lesson.position", cascade="all, delete-orphan"
    )


lesson_vocabulary = Table(
    "lesson_vocabulary",
    Base.metadata,
    Column("lesson_id", ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True),
    Column("vocabulary_id", ForeignKey("vocabulary_items.id", ondelete="CASCADE"), primary_key=True),
    Column("position", Integer, nullable=False, default=0),
)

lesson_grammar = Table(
    "lesson_grammar",
    Base.metadata,
    Column("lesson_id", ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True),
    Column("grammar_topic_id", ForeignKey("grammar_topics.id", ondelete="CASCADE"), primary_key=True),
)


class Lesson(TimestampMixin, Base):
    __tablename__ = "lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"), index=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    title: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    description: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    objectives: Mapped[dict[str, list[str]]] = mapped_column(JSONType, default=dict, nullable=False)
    # Short lesson-specific notes (markdown) by language; longer explanations live in GrammarTopic.
    notes: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    difficulty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # 1..5
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    xp_reward: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    is_free: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = _status_column()

    unit: Mapped[Unit] = relationship(back_populates="lessons")
    vocabulary: Mapped[list[VocabularyItem]] = relationship(
        secondary=lesson_vocabulary, order_by=lesson_vocabulary.c.position
    )
    grammar_topics: Mapped[list[GrammarTopic]] = relationship(secondary=lesson_grammar)
    examples: Mapped[list[ExampleSentence]] = relationship(
        back_populates="lesson", order_by="ExampleSentence.position", cascade="all, delete-orphan"
    )
    exercises: Mapped[list[Exercise]] = relationship(
        back_populates="lesson", order_by="Exercise.position", cascade="all, delete-orphan"
    )


class VocabularyItem(TimestampMixin, Base):
    """A lexicon entry. Also the dictionary backing transliteration and the tutor."""

    __tablename__ = "vocabulary_items"
    __table_args__ = (UniqueConstraint("arabic", "sense_key", name="uq_vocabulary_items_arabic_sense"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    arabic: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    # Distinguishes homographs, e.g. "zain:good" vs "zain:name".
    sense_key: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    transliteration: Mapped[str] = mapped_column(String(160), nullable=False)
    # Other common Latin spellings learners and Emiratis use (Arabizi etc.).
    transliteration_variants: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    # Other acceptable Arabic-script spellings.
    arabic_variants: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    translations: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    part_of_speech: Mapped[str | None] = mapped_column(String(32))
    # Modern Standard Arabic counterpart, used to explain dialect vs MSA differences.
    msa_equivalent: Mapped[str | None] = mapped_column(String(160))
    usage_notes: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    register: Mapped[str | None] = mapped_column(String(32))  # casual | neutral | formal | religious
    gender_form: Mapped[str | None] = mapped_column(String(16))  # m | f | pl | None
    tags: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    audio_asset_id: Mapped[int | None] = mapped_column(ForeignKey("audio_assets.id", ondelete="SET NULL"))
    status: Mapped[str] = _status_column()

    audio: Mapped[AudioAsset | None] = relationship()


class ExampleSentence(TimestampMixin, Base):
    __tablename__ = "example_sentences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    arabic: Mapped[str] = mapped_column(Text, nullable=False)
    transliteration: Mapped[str] = mapped_column(Text, nullable=False)
    translations: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    speaker: Mapped[str | None] = mapped_column(String(8))  # "A" / "B" for dialogues
    notes: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    audio_asset_id: Mapped[int | None] = mapped_column(ForeignKey("audio_assets.id", ondelete="SET NULL"))
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = _status_column()

    lesson: Mapped[Lesson | None] = relationship(back_populates="examples")
    audio: Mapped[AudioAsset | None] = relationship()


class GrammarTopic(TimestampMixin, Base):
    __tablename__ = "grammar_topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    title: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    # Markdown explanation per explanation language.
    explanation: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    # Structured examples: [{"arabic","transliteration","translations":{...}}]
    examples: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    level_code: Mapped[str | None] = mapped_column(String(32))
    tags: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    status: Mapped[str] = _status_column()


class Exercise(TimestampMixin, Base):
    """A gradeable exercise. `payload` holds type-specific prompt data (never the answers)."""

    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    # Stable identifier from seed files (e.g. "greetings:3" or "greetings:gen:matching:0"); null for admin-made.
    key: Mapped[str | None] = mapped_column(String(120), unique=True)
    type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    instruction: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    # Grading configuration that must not be sent to clients (e.g. correct option ids, rubric).
    grading: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    hints: Mapped[dict[str, list[str]]] = mapped_column(JSONType, default=dict, nullable=False)
    explanation: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    skill_tags: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    difficulty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    audio_asset_id: Mapped[int | None] = mapped_column(ForeignKey("audio_assets.id", ondelete="SET NULL"))
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = _status_column()

    lesson: Mapped[Lesson | None] = relationship(back_populates="exercises")
    answers: Mapped[list[ExerciseAnswer]] = relationship(
        back_populates="exercise", cascade="all, delete-orphan", order_by="ExerciseAnswer.id"
    )
    audio: Mapped[AudioAsset | None] = relationship()


class ExerciseAnswer(Base):
    """Answer key entries: canonical answers, accepted alternatives, spelling variants and known errors."""

    __tablename__ = "exercise_answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    script: Mapped[str] = mapped_column(String(8), default="ar", nullable=False)  # ar | latn | en | id
    feedback: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)

    exercise: Mapped[Exercise] = relationship(back_populates="answers")


class AudioAsset(TimestampMixin, Base):
    __tablename__ = "audio_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    transcript_arabic: Mapped[str | None] = mapped_column(Text)
    speaker_label: Mapped[str | None] = mapped_column(String(120))  # pseudonymous label, not a real name
    speaker_is_native_emirati: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    license: Mapped[str] = mapped_column(String(120), nullable=False)
    consent_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_notes: Mapped[str | None] = mapped_column(Text)
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    status: Mapped[str] = _status_column()


class RoleplayScenario(TimestampMixin, Base):
    """Scripted, curriculum-grounded dialogue used by the tutor's roleplay and conversation modes."""

    __tablename__ = "roleplay_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    mode: Mapped[str] = mapped_column(String(24), default="roleplay", nullable=False)  # roleplay|conversation
    title: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False)
    setting: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    tutor_role: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    learner_goal: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    level_code: Mapped[str] = mapped_column(String(32), nullable=False)
    cultural_notes: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    # [{"tutor": {arabic, transliteration, translations}, "expected": [{"patterns": [...], "reply": {...}}],
    #   "hint": {...}, "model_answer": {arabic, transliteration, translations}}]
    steps: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = _status_column()
