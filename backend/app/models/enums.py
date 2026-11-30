from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    STUDENT = "student"
    CONTENT_EDITOR = "content_editor"
    LANGUAGE_REVIEWER = "language_reviewer"
    ADMIN = "admin"


class ContentStatus(StrEnum):
    """Editorial workflow. Only PUBLISHED content is native-speaker approved and live.

    draft -> awaiting_review -> approved -> published
                       \\-> rejected -> draft
    """

    DRAFT = "draft"
    AWAITING_REVIEW = "awaiting_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"


class LevelCode(StrEnum):
    BEGINNER = "beginner"
    ELEMENTARY = "elementary"
    INTERMEDIATE = "intermediate"
    UPPER_INTERMEDIATE = "upper_intermediate"
    ADVANCED = "advanced"


LEVEL_ORDER = [lc.value for lc in LevelCode]


class ExerciseType(StrEnum):
    MULTIPLE_CHOICE = "multiple_choice"
    TRANSLATION = "translation"
    FILL_BLANK = "fill_blank"
    SENTENCE_CONSTRUCTION = "sentence_construction"
    WORD_ORDER = "word_order"
    MATCHING = "matching"
    ARABIC_SPELLING = "arabic_spelling"
    TRANSLITERATION_SPELLING = "transliteration_spelling"
    LISTENING = "listening"
    WRITING = "writing"
    GRAMMAR = "grammar"
    CONVERSATION_RESPONSE = "conversation_response"


class AnswerKind(StrEnum):
    CANONICAL = "canonical"  # the model answer shown to learners
    ACCEPTED = "accepted"  # an equally correct alternative phrasing
    SPELLING_VARIANT = "spelling_variant"  # correct, but a different (acceptable) spelling
    KNOWN_ERROR = "known_error"  # a common mistake with targeted feedback


class Verdict(StrEnum):
    CORRECT = "correct"
    ACCEPTED_VARIANT = "accepted_variant"
    SPELLING_VARIANT = "spelling_variant"
    PARTIAL = "partial"
    INCORRECT = "incorrect"


PASSING_VERDICTS = {Verdict.CORRECT, Verdict.ACCEPTED_VARIANT, Verdict.SPELLING_VARIANT}


class ScriptPreference(StrEnum):
    ARABIC = "arabic"
    LATIN = "latin"
    BOTH = "both"


class LessonStatus(StrEnum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class TutorMode(StrEnum):
    CONVERSATION = "conversation"
    TEACHER = "teacher"
    WRITING_EXAMINER = "writing_examiner"
    ROLEPLAY = "roleplay"
    REVISION_COACH = "revision_coach"


class Plan(StrEnum):
    FREE = "free"
    PREMIUM = "premium"
    INSTITUTIONAL = "institutional"


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    CANCELED = "canceled"
    EXPIRED = "expired"


class OrgRole(StrEnum):
    STUDENT = "student"
    TEACHER = "teacher"
    ORG_ADMIN = "org_admin"
