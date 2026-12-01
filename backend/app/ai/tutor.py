"""The Al Ramsa tutor.

Architecture (per learner turn):

    learner input
        │
        ├─► language analysis (script detection, lexicon segmentation, writing analyser)
        ├─► curriculum retrieval (lexicon entries, grammar topics, scenarios)
        ├─► mode policy (teacher / writing examiner / conversation / roleplay / revision coach)
        │       └─ deterministic, curriculum-grounded response  ← always available
        ├─► optional LLM enrichment (local provider, grounded prompt)
        │       └─ validation against the lexicon (flag/reject unverified Arabic)
        └─► structured reply: blocks + provenance metadata

The deterministic baseline is the product's guaranteed behaviour. An LLM, when
configured, only adds explanatory prose and is never trusted for language facts.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import prompts
from app.ai.providers import ChatMessage, InferenceError, get_provider
from app.ai.validation import validate_generated
from app.language import arabic as ar
from app.language import latin as la
from app.language.lexicon import LexEntry, Lexicon
from app.models import (
    Exercise,
    ExerciseAttempt,
    GrammarTopic,
    LessonProgress,
    RoleplayScenario,
    TutorConversation,
    User,
)
from app.models.enums import LEVEL_ORDER, LessonStatus, TutorMode, Verdict
from app.services import progress
from app.services.content import exercise_dict, visible_statuses
from app.services.grading import GradingError, grade, tr
from app.services.writing import analyze_text

log = logging.getLogger("aeai.tutor")

BASELINE_PROVIDER = "aeai-baseline"
ROLEPLAY_XP = 15
COACH_XP_PER_CORRECT = 5


@dataclass
class TutorReply:
    blocks: list[dict[str, Any]] = field(default_factory=list)
    grounding: list[dict[str, Any]] = field(default_factory=list)
    provider: str = BASELINE_PROVIDER
    validation: dict[str, Any] | None = None
    events: list[dict[str, Any]] = field(default_factory=list)  # xp, completion, achievements

    def text(self, t: str) -> TutorReply:
        self.blocks.append({"type": "text", "text": t})
        return self

    def arabic(
        self,
        arabic: str,
        translit: str | None,
        translation: str | None,
        label: str | None = None,
        verified: bool | None = None,
    ) -> TutorReply:
        self.blocks.append(
            {
                "type": "arabic",
                "arabic": arabic,
                "transliteration": translit,
                "translation": translation,
                "label": label,
                "verified": verified,
            }
        )
        return self

    def notice(self, level: str, t: str) -> TutorReply:
        self.blocks.append({"type": "notice", "level": level, "text": t})
        return self

    def summary(self) -> str:
        parts = []
        for b in self.blocks:
            if b["type"] in ("text", "notice"):
                parts.append(b["text"])
            elif b["type"] == "arabic":
                parts.append(b["arabic"])
        return "\n".join(parts)[:4000]

    def data(self) -> dict[str, Any]:
        return {
            "blocks": self.blocks,
            "grounding": self.grounding,
            "provider": self.provider,
            "validation": self.validation,
            "events": self.events,
        }


@dataclass
class TutorContext:
    db: Session
    user: User
    lexicon: Lexicon
    lang: str
    level: str
    conversation: TutorConversation

    @property
    def script_pref(self) -> str:
        return self.user.preferences.script_preference

    @property
    def is_beginner(self) -> bool:
        return LEVEL_ORDER.index(self.level) <= 1 if self.level in LEVEL_ORDER else True


def _line(reply: TutorReply, line: dict[str, Any] | None, lang: str, label: str | None = None) -> None:
    if line:
        reply.arabic(line["arabic"], line.get("transliteration"), tr(line.get("translations"), lang), label)


def _card_block(entries: list[LexEntry], lang: str) -> dict[str, Any]:
    return {"type": "lexicon", "entries": [e.card(lang) for e in entries]}


def _unverified_notice(entries: list[LexEntry]) -> str | None:
    if any(not e.verified for e in entries):
        return (
            "This content is from the prototype's draft curriculum and is still awaiting review by native Emirati teachers. "
            "Treat it as a well-informed draft, not a verified reference."
        )
    return None


# ====================================================================== intents (teacher)

_HOW_SAY = re.compile(
    r"(?:how (?:do|would|can|should) (?:i|you|we) say|what(?:'s| is) the (?:emirati |arabic )?(?:word|phrase) for|"
    r"translate|how to say|say)\s+[\"“']?(.+?)[\"”']?(?:\s+in (?:emirati|arabic|emirati arabic|the dialect))?\s*\??$",
    re.I,
)
_X_IN_ARABIC = re.compile(r"^[\"“']?(.+?)[\"”']?\s+in (?:emirati|arabic|emirati arabic)\s*\??$", re.I)
_WHAT_MEAN = re.compile(
    r"what (?:does|is)\s+[\"“']?(.+?)[\"”']?\s+mean\??$|meaning of\s+[\"“']?(.+?)[\"”']?\??$", re.I
)
_TOPIC_KEYWORDS: list[tuple[re.Pattern[str], list[str]]] = [
    (re.compile(r"\b(msa|fus-?ha|standard arabic|formal arabic|classical)\b", re.I), ["msa-vs-emirati"]),
    (
        re.compile(r"\b(pronoun\w*|pronunc\w*|sound|accent|letter|qaf|ق)\b", re.I),
        ["emirati-sounds", "arabizi-guide"],
    ),
    (re.compile(r"\b(arabizi|transliterat\w*|latin|numbers? in words|7|3arabi)\b", re.I), ["arabizi-guide"]),
    (re.compile(r"\b(negat\w*|not|mub|mob|don'?t)\b", re.I), ["negation-ma-mub"]),
    (re.compile(r"\b(pronoun|i, you|he|she|we|they)\b", re.I), ["pronouns-and-gender"]),
    (
        re.compile(r"\b(gender|feminine|masculine|woman|women|female|male|man|men)\b", re.I),
        ["addressing-men-and-women"],
    ),
    (re.compile(r"\b(possess\w*|my |your |his |her |suffix|ending)\b", re.I), ["possessive-suffixes"]),
    (re.compile(r"\b(imperative|command|order someone|come)\b", re.I), ["imperatives-gender"]),
    (re.compile(r"\b(greet\w*|hello|salam|reply)\b", re.I), ["greeting-pairs"]),
]
_ENGLISH_WORDS = {
    "what",
    "how",
    "does",
    "mean",
    "means",
    "why",
    "the",
    "is",
    "can",
    "you",
    "i",
    "do",
    "say",
    "explain",
    "help",
    "word",
    "please",
    "which",
    "when",
    "difference",
    "between",
}


def looks_like_english_question(text: str) -> bool:
    words = re.findall(r"[a-zA-Z']+", text.lower())
    return (
        sum(1 for w in words if w in _ENGLISH_WORDS) >= 2
        or text.strip().endswith("?")
        and len(words) >= 4
        and sum(1 for w in words if w in _ENGLISH_WORDS) >= 1
    )


def _grammar_topics(db: Session, slugs: list[str]) -> list[GrammarTopic]:
    if not slugs:
        return []
    rows = db.scalars(
        select(GrammarTopic).where(GrammarTopic.slug.in_(slugs), GrammarTopic.status.in_(visible_statuses()))
    ).all()
    order = {s: i for i, s in enumerate(slugs)}
    return sorted(rows, key=lambda g: order.get(g.slug, 99))


def _grammar_block(g: GrammarTopic, lang: str) -> dict[str, Any]:
    return {
        "type": "grammar",
        "slug": g.slug,
        "title": tr(g.title, lang),
        "markdown": tr(g.explanation, lang),
        "verified": g.status in ("approved", "published"),
    }


def teacher_answer(ctx: TutorContext, text: str, reply: TutorReply) -> TutorReply:
    lex, lang, q = ctx.lexicon, ctx.lang, text.strip()
    q_clean = q.rstrip("?!. ")
    # 1. "how do I say X" / "X in Arabic"
    m = _HOW_SAY.search(q_clean + "?") or _X_IN_ARABIC.search(q_clean)
    if m and ar.detect_script(m.group(1)) != "ar":
        phrase = m.group(1).strip()
        hits = lex.search(phrase, lang, limit=4)
        exact = [
            e
            for e in hits
            if la.english_normalize(tr(e.translations, lang)).startswith(la.english_normalize(phrase))
        ]
        best = exact or hits
        if best:
            top = best[0]
            reply.text(f"Here's how to say “{phrase}” in Emirati Arabic:")
            reply.arabic(top.arabic, top.transliteration, tr(top.translations, lang), verified=top.verified)
            if top.msa_equivalent:
                reply.text(
                    f"In Modern Standard Arabic you would say {top.msa_equivalent}. In conversation, the Emirati form sounds more natural."
                )
            if top.usage_notes and tr(top.usage_notes, lang):
                reply.text(tr(top.usage_notes, lang))
            if len(best) > 1:
                reply.text("Related entries from the Al Ramsa lexicon:")
                reply.blocks.append(_card_block(best[1:4], lang))
            reply.grounding += [{"kind": e.kind, "id": e.id} for e in best[:4]]
            if n := _unverified_notice(best[:1]):
                reply.notice("unverified", n)
            return reply
        reply.text(
            f"I don't have “{phrase}” in the Al Ramsa lexicon yet, so I won't guess at a translation "
            "that might be wrong. Try a simpler word, or ask about something from your lessons."
        )
        return reply
    # 2. "what does X mean" / bare Arabic or transliteration
    m = _WHAT_MEAN.search(q_clean + "?") if "mean" in q.lower() else None
    term = (
        (m.group(1) or m.group(2)).strip()
        if m
        else (
            q_clean
            if ar.detect_script(q_clean) == "ar"
            or len(q_clean.split()) <= 3
            and not looks_like_english_question(q)
            else None
        )
    )
    if term:
        entry = lex.lookup_arabic(term) if ar.detect_script(term) == "ar" else lex.lookup_latin(term)
        if entry:
            reply.text(f"{entry.arabic} ({entry.transliteration}) means “{tr(entry.translations, lang)}”.")
            if entry.kind == "sentence":
                reply.arabic(
                    entry.arabic, entry.transliteration, tr(entry.translations, lang), verified=entry.verified
                )
            if entry.msa_equivalent:
                reply.text(f"The Modern Standard Arabic equivalent is {entry.msa_equivalent}.")
            if tr(entry.usage_notes, lang):
                reply.text(tr(entry.usage_notes, lang))
            if entry.part_of_speech:
                reply.text(f"Type: {entry.part_of_speech}.")
            reply.grounding.append({"kind": entry.kind, "id": entry.id})
            if n := _unverified_notice([entry]):
                reply.notice("unverified", n)
            return reply
        msa = lex.lookup_msa(term) if ar.detect_script(term) == "ar" else []
        if msa:
            e = msa[0]
            reply.text(f"“{term}” is Modern Standard Arabic. The everyday Emirati equivalent is:")
            reply.arabic(e.arabic, e.transliteration, tr(e.translations, lang), verified=e.verified)
            reply.grounding.append({"kind": e.kind, "id": e.id})
            return reply
        near = lex.nearest_arabic(term) if ar.detect_script(term) == "ar" else lex.nearest_latin(term)
        if near:
            reply.text(f"I couldn't find “{term}” exactly. Did you mean one of these?")
            reply.blocks.append(_card_block(near, lang))
            return reply
        if m:
            reply.text(f"“{term}” isn't in the Al Ramsa lexicon yet, so I can't give you a verified meaning.")
            return reply
    # 3. grammar / topic questions
    slugs: list[str] = []
    for pattern, topic_slugs in _TOPIC_KEYWORDS:
        if pattern.search(q):
            slugs += [s for s in topic_slugs if s not in slugs]
    topics = _grammar_topics(ctx.db, slugs[:2])
    if topics:
        reply.text("Here's what the Al Ramsa curriculum says:")
        for g in topics:
            reply.blocks.append(_grammar_block(g, lang))
            reply.grounding.append({"kind": "grammar", "id": g.id})
        if any(g.status not in ("approved", "published") for g in topics):
            reply.notice("unverified", "These explanations are awaiting native-speaker review.")
        return reply
    # 4. general retrieval
    hits = lex.search(q, lang, limit=4)
    if hits:
        reply.text("I found these related entries in the Al Ramsa lexicon:")
        reply.blocks.append(_card_block(hits, lang))
        reply.grounding += [{"kind": e.kind, "id": e.id} for e in hits]
        return reply
    reply.text(
        "I couldn't find that in the Al Ramsa curriculum yet. I only teach from reviewed curriculum data, so I'd rather "
        "say so than guess. Try asking: “How do I say thank you?”, “What does وايد mean?”, or “What's the "
        "difference between Emirati and MSA?”"
    )
    return reply


# ====================================================================== writing examiner


def examine_writing(ctx: TutorContext, text: str, reply: TutorReply) -> TutorReply:
    lex, lang = ctx.lexicon, ctx.lang
    analysis = analyze_text(text, lex, lang)
    if analysis.script == "none":
        reply.text("Send me a sentence in Emirati Arabic (Arabic script or Latin letters) and I'll check it.")
        return reply
    counts: dict[str, int] = {}
    for t in analysis.tokens:
        counts[t["status"]] = counts.get(t["status"], 0) + 1
    errors = [i for i in analysis.issues if i["severity"] == "error"]
    suggestions = [i for i in analysis.issues if i["severity"] == "suggestion"]
    variants = [i for i in analysis.issues if i["severity"] == "info"]
    unverified = [i for i in analysis.issues if i["severity"] == "unverified"]

    if not errors and not suggestions and not unverified:
        reply.text(
            "This looks right. Every word matches the Al Ramsa lexicon."
            if not variants
            else "This looks right. You used some alternative spellings, which are fine:"
        )
    else:
        parts = []
        if errors:
            parts.append(f"{len(errors)} probable spelling mistake{'s' if len(errors) > 1 else ''}")
        if suggestions:
            parts.append(
                f"{len(suggestions)} Modern Standard Arabic form{'s' if len(suggestions) > 1 else ''} with an Emirati alternative"
            )
        if unverified:
            parts.append(f"{len(unverified)} word{'s' if len(unverified) > 1 else ''} I can't verify")
        reply.text("I checked your sentence and found " + ", ".join(parts) + ".")
    reply.blocks.append(
        {
            "type": "corrections",
            "script": analysis.script,
            "tokens": analysis.tokens,
            "items": analysis.issues,
        }
    )

    corrected = []
    for t in analysis.tokens:
        issue = t.get("issue")
        if issue and issue["severity"] in ("error", "suggestion") and issue.get("suggestion"):
            corrected.append(issue["suggestion"])
        else:
            corrected.append(t["text"])
    corrected_text = " ".join(corrected)
    if errors or suggestions:
        if analysis.script == "ar":
            conv = lex.arabic_to_latin(corrected_text)
            reply.arabic(
                corrected_text,
                conv.output if conv.fully_from_dictionary else None,
                None,
                label="Suggested version",
            )
        else:
            reply.arabic(
                lex.latin_to_arabic(corrected_text).output, corrected_text, None, label="Suggested version"
            )
    if analysis.natural_alternative:
        na = analysis.natural_alternative
        reply.text("A natural way to say something similar, from the curriculum:")
        reply.arabic(na["arabic"], na["transliteration"], na["meaning"], verified=na["verified"])
    if unverified:
        reply.notice(
            "unverified",
            "Words marked “can't verify” aren't in Al Ramsa's lexicon yet. They may be perfectly "
            "correct; Al Ramsa just won't pretend to know.",
        )
    if variants:
        reply.notice(
            "info", "Spelling variants are not mistakes: Emirati Arabic is written in several accepted ways."
        )
    reply.grounding += [
        {"kind": t["entry"]["kind"], "id": t["entry"]["id"]} for t in analysis.tokens if t.get("entry")
    ]
    progress.record_skill_outcome(
        ctx.db,
        ctx.user,
        ["writing"]
        + (["spelling:arabic" if analysis.script == "ar" else "spelling:latin"] if errors else []),
        not errors,
    )
    return reply


# ====================================================================== scenarios (roleplay / conversation)


def scenario_opening(ctx: TutorContext, scenario: RoleplayScenario, reply: TutorReply) -> TutorReply:
    lang = ctx.lang
    reply.blocks.append(
        {
            "type": "scenario",
            "title": tr(scenario.title, lang),
            "setting": tr(scenario.setting, lang),
            "role": tr(scenario.tutor_role, lang),
            "goal": tr(scenario.learner_goal, lang),
            "cultural_notes": tr(scenario.cultural_notes, lang),
            "steps": len(scenario.steps),
            "verified": scenario.status in ("approved", "published"),
        }
    )
    if scenario.steps:
        _line(reply, scenario.steps[0]["tutor"], lang)
    reply.text(
        "Reply in Emirati Arabic, in Arabic script or Latin letters. Type “hint” if you're stuck, or “skip” to see a model answer."
    )
    ctx.conversation.state = {"scenario_id": scenario.id, "step": 0, "attempts": 0}
    return reply


def _matches(text: str, patterns: list[str], lex: Lexicon) -> bool:
    from app.services.grading import _criterion_met

    return _criterion_met(text, patterns, lex)


def scenario_turn(ctx: TutorContext, text: str, reply: TutorReply) -> TutorReply:
    lang, conv = ctx.lang, ctx.conversation
    state = dict(conv.state or {})
    scenario = ctx.db.get(RoleplayScenario, state.get("scenario_id")) if state.get("scenario_id") else None
    if scenario is None:
        return free_conversation(ctx, text, reply)
    step_i = int(state.get("step", 0))
    if conv.completed_at is not None or step_i >= len(scenario.steps):
        reply.text(
            "This scene is finished. Start another scenario, or keep chatting and I'll answer as your teacher."
        )
        return teacher_answer(ctx, text, reply) if text.strip() else reply
    step = scenario.steps[step_i]
    command = text.strip().lower()

    if command in {"hint", "?", "help"}:
        reply.text("Hint: " + tr(step.get("hint"), lang))
        return reply
    if command == "skip":
        _model_and_advance(ctx, scenario, state, step, reply, skipped=True)
        return reply

    matched = None
    for exp in step.get("expected", []):
        if _matches(text, exp.get("patterns", []), ctx.lexicon):
            matched = exp
            break

    if matched is None and ar.detect_script(text) == "latn" and looks_like_english_question(text):
        teacher_answer(ctx, text, reply)
        reply.text("Now, back to the scene. Try replying to:")
        _line(reply, step["tutor"], lang)
        return reply

    analysis = analyze_text(text, ctx.lexicon, lang)
    small_fixes = [i for i in analysis.issues if i["severity"] in ("error", "suggestion")]

    if matched is not None:
        progress.record_skill_outcome(ctx.db, ctx.user, ["conversation"], True)
        reply.text(_praise(step_i))
        if small_fixes:
            reply.blocks.append(
                {
                    "type": "corrections",
                    "script": analysis.script,
                    "tokens": analysis.tokens,
                    "items": small_fixes,
                }
            )
        reply_line = matched.get("reply")
        _line(reply, reply_line, lang)
        _advance(ctx, scenario, state, reply, already_said=reply_line)
        return reply

    state["attempts"] = int(state.get("attempts", 0)) + 1
    progress.record_skill_outcome(ctx.db, ctx.user, ["conversation"], False)
    if state["attempts"] < 2:
        reply.text("Not quite what I was expecting here. " + "Hint: " + tr(step.get("hint"), lang))
        if small_fixes:
            reply.blocks.append(
                {
                    "type": "corrections",
                    "script": analysis.script,
                    "tokens": analysis.tokens,
                    "items": small_fixes,
                }
            )
        conv.state = state
        return reply
    _model_and_advance(ctx, scenario, state, step, reply, skipped=False)
    return reply


def _praise(i: int) -> str:
    return ["Great!", "Nice, that works.", "Well said!", "Exactly.", "Perfect."][i % 5]


def _model_and_advance(
    ctx: TutorContext,
    scenario: RoleplayScenario,
    state: dict[str, Any],
    step: dict[str, Any],
    reply: TutorReply,
    skipped: bool,
) -> None:
    reply.text(
        "Here's one natural answer:"
        if skipped
        else "Let's keep going. Here's one natural answer you could use:"
    )
    _line(reply, step.get("model_answer"), ctx.lang, label="Model answer")
    first_reply = next((e.get("reply") for e in step.get("expected", []) if e.get("reply")), None)
    _line(reply, first_reply, ctx.lang)
    _advance(ctx, scenario, state, reply, already_said=first_reply)


def _advance(
    ctx: TutorContext,
    scenario: RoleplayScenario,
    state: dict[str, Any],
    reply: TutorReply,
    already_said: dict[str, Any] | None,
) -> None:
    state["step"] = int(state.get("step", 0)) + 1
    state["attempts"] = 0
    conv = ctx.conversation
    if state["step"] >= len(scenario.steps):
        conv.completed_at = datetime.now(UTC)
        conv.state = state
        xp = progress.award_xp(ctx.db, ctx.user, ROLEPLAY_XP, "tutor", f"scenario:{scenario.slug}")
        reply.events.append({"type": "scenario_completed", "xp": xp})
        reply.text(f"Scene complete. Well done! +{xp} XP.")
        if tr(scenario.cultural_notes, ctx.lang):
            reply.notice("culture", tr(scenario.cultural_notes, ctx.lang))
        return
    nxt = scenario.steps[state["step"]]["tutor"]
    said = ar.loose_normalize(already_said["arabic"]) if already_said else ""
    if nxt and ar.loose_normalize(nxt["arabic"]) not in said:
        _line(reply, nxt, ctx.lang)
    conv.state = state


def free_conversation(ctx: TutorContext, text: str, reply: TutorReply) -> TutorReply:
    """Open conversation without a script: analyse the learner's Arabic, respond with grounded material."""
    if looks_like_english_question(text) or ar.detect_script(text) == "none":
        return teacher_answer(ctx, text, reply)
    analysis = analyze_text(text, ctx.lexicon, ctx.lang)
    fixes = [i for i in analysis.issues if i["severity"] in ("error", "suggestion")]
    known = [t["entry"] for t in analysis.tokens if t.get("entry")]
    if known:
        reply.text("I understood: " + ", ".join(f"{k['arabic']} (“{k['meaning']}”)" for k in known[:4]) + ".")
    if fixes:
        reply.blocks.append(
            {"type": "corrections", "script": analysis.script, "tokens": analysis.tokens, "items": fixes}
        )
    scen = ctx.db.scalars(
        select(RoleplayScenario)
        .where(RoleplayScenario.status.in_(visible_statuses()))
        .order_by(RoleplayScenario.position)
        .limit(3)
    ).all()
    reply.text(
        "For guided practice where I can respond meaningfully, pick a scenario. "
        "Open-ended free chat needs the optional local language model."
    )
    reply.blocks.append(
        {
            "type": "scenario_suggestions",
            "items": [{"id": s.id, "title": tr(s.title, ctx.lang)} for s in scen],
        }
    )
    return reply


# ====================================================================== revision coach


def coach_queue(ctx: TutorContext, size: int = 6) -> tuple[list[int], list[dict[str, Any]]]:
    db, user = ctx.db, ctx.user
    weak = progress.top_weaknesses(db, user)
    weak_tags = [w.skill_tag for w in weak]
    statuses = visible_statuses()
    wrong_ids = list(
        dict.fromkeys(
            db.scalars(
                select(ExerciseAttempt.exercise_id)
                .where(
                    ExerciseAttempt.user_id == user.id,
                    ExerciseAttempt.verdict.in_([Verdict.INCORRECT.value, Verdict.PARTIAL.value]),
                )
                .order_by(ExerciseAttempt.created_at.desc())
                .limit(40)
            )
        )
    )
    queue: list[int] = []
    for eid in wrong_ids:
        ex = db.get(Exercise, eid)
        if ex and ex.status in statuses and eid not in queue:
            queue.append(eid)
        if len(queue) >= size // 2 + 1:
            break
    completed_lessons = list(
        db.scalars(
            select(LessonProgress.lesson_id).where(
                LessonProgress.user_id == user.id,
                LessonProgress.status.in_([LessonStatus.COMPLETED.value, LessonStatus.IN_PROGRESS.value]),
            )
        )
    )
    if completed_lessons:
        candidates = db.scalars(
            select(Exercise)
            .where(Exercise.lesson_id.in_(completed_lessons), Exercise.status.in_(statuses))
            .order_by(Exercise.id)
        ).all()
        scored = sorted(candidates, key=lambda e: -len(set(e.skill_tags) & set(weak_tags)))
        for ex in scored:
            if ex.id not in queue and ex.type not in ("writing",):
                queue.append(ex.id)
            if len(queue) >= size:
                break
    return queue, [
        {"skill": w.skill_tag, "errors": w.error_count, "successes": w.success_count} for w in weak
    ]


def _skill_label(tag: str) -> str:
    labels = {
        "spelling:latin": "spelling in Latin letters",
        "spelling:arabic": "spelling in Arabic script",
        "grammar:gender": "addressing men vs women",
        "grammar:negation": "negation (mā / mub)",
        "msa_vs_dialect": "Emirati vs MSA words",
        "vocab": "vocabulary",
        "word_order": "word order",
        "listening": "listening",
        "conversation": "conversation replies",
        "translation": "translation",
    }
    return labels.get(tag, tag.replace("grammar:", "grammar: ").replace("_", " "))


def coach_start(ctx: TutorContext, reply: TutorReply) -> TutorReply:
    queue, weak = coach_queue(ctx)
    ctx.conversation.state = {"queue": queue, "index": 0, "correct": 0}
    if not queue:
        reply.text(
            "I don't have enough of your practice history yet to build a personalised set. Complete a lesson "
            "or two and I'll pick out what to revise."
        )
        ctx.conversation.completed_at = datetime.now(UTC)
        return reply
    if weak:
        reply.text("Based on your recent answers, these are the areas to strengthen:")
        reply.blocks.append(
            {"type": "weaknesses", "items": [{**w, "label": _skill_label(w["skill"])} for w in weak]}
        )
    else:
        reply.text("You're doing well. Here's a quick mixed review of what you've studied.")
    reply.text(f"I've prepared {len(queue)} practice questions. Let's start.")
    _coach_present(ctx, reply)
    return reply


def _coach_present(ctx: TutorContext, reply: TutorReply) -> None:
    state = ctx.conversation.state
    ex = ctx.db.get(Exercise, state["queue"][state["index"]])
    if ex is None:
        return
    reply.blocks.append(
        {
            "type": "exercise",
            "index": state["index"] + 1,
            "total": len(state["queue"]),
            "exercise": exercise_dict(ex, ctx.lang, ctx.db),
        }
    )


def coach_turn(
    ctx: TutorContext, text: str, response: dict[str, Any] | None, action: str | None, reply: TutorReply
) -> TutorReply:
    state = dict(ctx.conversation.state or {})
    queue = state.get("queue") or []
    idx = int(state.get("index", 0))
    if ctx.conversation.completed_at or idx >= len(queue):
        reply.text("This revision set is complete. Start a new revision session any time for a fresh set.")
        return reply
    ex = ctx.db.get(Exercise, queue[idx])
    if ex is None:
        state["index"] = idx + 1
        ctx.conversation.state = state
        return reply
    if action == "hint":
        hints = ex.hints.get(ctx.lang) or ex.hints.get("en") or []
        reply.text("Hint: " + (hints[0] if hints else "Think about what you learned in the lesson."))
        return reply
    if response is None:
        if looks_like_english_question(text):
            return teacher_answer(ctx, text, reply)
        response = {"text": text}
    try:
        result = grade(ex, response, ctx.lexicon, ctx.lang)
    except GradingError as exc:
        reply.text(f"I couldn't read that answer ({exc}). Try again using the answer box.")
        return reply
    progress.record_skill_outcome(ctx.db, ctx.user, ex.skill_tags, result.passed)
    progress.schedule_review(ctx.db, ctx.user, ex.id, result.passed)
    ctx.db.add(
        ExerciseAttempt(
            user_id=ctx.user.id,
            exercise_id=ex.id,
            response=response,
            verdict=result.verdict.value,
            score=result.score,
            is_first_attempt=False,
            feedback=result.as_dict(),
        )
    )
    reply.blocks.append({"type": "grade", "exercise_id": ex.id, "result": result.as_dict()})
    if result.passed:
        state["correct"] = int(state.get("correct", 0)) + 1
    state["index"] = idx + 1
    ctx.conversation.state = state
    if state["index"] >= len(queue):
        ctx.conversation.completed_at = datetime.now(UTC)
        xp = progress.award_xp(ctx.db, ctx.user, COACH_XP_PER_CORRECT * state["correct"], "review", "coach")
        reply.text(
            f"Revision complete: {state['correct']} of {len(queue)} correct." + (f" +{xp} XP." if xp else "")
        )
        reply.events.append(
            {"type": "revision_completed", "xp": xp, "correct": state["correct"], "total": len(queue)}
        )
    else:
        _coach_present(ctx, reply)
    return reply


# ====================================================================== LLM enrichment


def maybe_enrich(ctx: TutorContext, user_text: str, reply: TutorReply, mode: str) -> None:
    provider = get_provider()
    if mode not in (TutorMode.TEACHER.value, TutorMode.WRITING_EXAMINER.value, TutorMode.CONVERSATION.value):
        return
    if not provider.is_available():
        return
    grounding_entries = []
    for g in reply.grounding[:8]:
        entry = ctx.lexicon.by_id.get((g["kind"], g["id"]))
        if entry:
            grounding_entries.append(entry)
    system = prompts.system_prompt(mode, ctx.level, ctx.lang, ctx.script_pref)
    context = prompts.grounding_context(grounding_entries, reply.blocks, ctx.lang)
    history = [m for m in ctx.conversation.messages[-6:] if m.role in ("user", "tutor")]
    messages = [ChatMessage("system", system), ChatMessage("system", context)]
    for m in history:
        messages.append(ChatMessage("user" if m.role == "user" else "assistant", m.content[:800]))
    messages.append(ChatMessage("user", user_text[:1500]))
    try:
        result = provider.generate(messages, max_tokens=300, temperature=0.3)
    except InferenceError as exc:
        log.warning("LLM enrichment failed, baseline only: %s", exc)
        return
    text = result.text.replace("[DRAFT]", "").strip()
    report = validate_generated(text, ctx.lexicon)
    reply.validation = report.as_dict()
    if not report.accepted:
        log.info("LLM output rejected by validation: %s", report.reasons)
        return
    reply.provider = f"{BASELINE_PROVIDER}+{result.provider}:{result.model}"
    reply.blocks.append(
        {"type": "llm", "text": result.text, "model": result.model, "unverified_arabic": report.unverified}
    )


# ====================================================================== entry points


def start_conversation(ctx: TutorContext, scenario: RoleplayScenario | None) -> TutorReply:
    reply = TutorReply()
    mode = ctx.conversation.mode
    if mode in (TutorMode.ROLEPLAY.value, TutorMode.CONVERSATION.value) and scenario is not None:
        return scenario_opening(ctx, scenario, reply)
    if mode == TutorMode.REVISION_COACH.value:
        return coach_start(ctx, reply)
    intro = {
        TutorMode.TEACHER.value: "Ask me anything about Emirati Arabic: vocabulary (“How do I say thank you?”), meanings "
        "(“What does وايد mean?”), grammar, pronunciation, or how Emirati differs from Modern Standard Arabic.",
        TutorMode.WRITING_EXAMINER.value: "Send me a sentence in Emirati Arabic, in Arabic script or Latin letters. I'll "
        "check each word against the Al Ramsa lexicon, separate real mistakes from acceptable spelling variants, and "
        "suggest a natural alternative.",
        TutorMode.CONVERSATION.value: "Let's chat! Write to me in Emirati Arabic. For the best practice, choose a guided "
        "conversation topic.",
    }
    reply.text(intro.get(mode, "How can I help?"))
    return reply


def respond(
    ctx: TutorContext, text: str, response: dict[str, Any] | None = None, action: str | None = None
) -> TutorReply:
    reply = TutorReply()
    mode = ctx.conversation.mode
    if mode == TutorMode.TEACHER.value:
        teacher_answer(ctx, text, reply)
    elif mode == TutorMode.WRITING_EXAMINER.value:
        if (
            looks_like_english_question(text)
            and ar.detect_script(text) == "latn"
            and not ctx.lexicon.lookup_latin(text)
        ):
            teacher_answer(ctx, text, reply)
        else:
            examine_writing(ctx, text, reply)
    elif mode in (TutorMode.ROLEPLAY.value, TutorMode.CONVERSATION.value):
        if action == "hint":
            text = "hint"
        elif action == "skip":
            text = "skip"
        scenario_turn(ctx, text, reply)
    elif mode == TutorMode.REVISION_COACH.value:
        coach_turn(ctx, text, response, action, reply)
    else:
        reply.text("Unknown tutor mode.")
    if text and action is None and response is None:
        maybe_enrich(ctx, text, reply, mode)
    return reply
