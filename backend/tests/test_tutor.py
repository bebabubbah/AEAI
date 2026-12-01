"""Al Ramsa tutor: grounding, honesty about unverified language, modes, validation and limits."""

from unittest.mock import patch

from sqlalchemy.orm import Session

from app.ai.providers.base import GenerationResult
from app.ai.validation import validate_generated
from app.core.config import get_settings
from app.language.lexicon import get_lexicon
from tests.conftest import ApiClient, onboard, register


def new_conv(api: ApiClient, mode: str, scenario_id: int | None = None) -> str:
    r = api.post("/api/tutor/conversations", json={"mode": mode, "scenario_id": scenario_id})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def say(api: ApiClient, cid: str, text: str = "", **kw) -> dict:
    r = api.post(f"/api/tutor/conversations/{cid}/messages", json={"text": text, **kw})
    assert r.status_code == 200, r.text
    return r.json()["tutor_message"]["data"]


def blocks(data: dict, type_: str) -> list[dict]:
    return [b for b in data["blocks"] if b["type"] == type_]


def test_status_reports_baseline_engine(api: ApiClient):
    register(api)
    s = api.get("/api/tutor/status").json()
    assert s["engine"] == "aeai-baseline" and s["llm_enrichment"] is False
    assert len(s["modes"]) == 5 and "provider" not in s  # internal provider details hidden from students


def test_teacher_how_do_i_say_is_grounded_and_flags_unverified(api: ApiClient):
    register(api)
    onboard(api)
    cid = new_conv(api, "teacher")
    data = say(api, cid, "How do I say tomorrow?")
    ar = blocks(data, "arabic")
    assert ar and ar[0]["arabic"] == "باچر"
    assert data["grounding"] and data["provider"] == "aeai-baseline"
    assert blocks(data, "notice")[0]["level"] == "unverified"


def test_teacher_meaning_and_msa(api: ApiClient):
    register(api)
    onboard(api)
    cid = new_conv(api, "teacher")
    data = say(api, cid, "What does وايد mean?")
    assert "very" in data["blocks"][0]["text"]
    data = say(api, cid, "ماذا")
    assert "Modern Standard Arabic" in data["blocks"][0]["text"]
    assert blocks(data, "arabic")[0]["arabic"] == "شو"


def test_teacher_refuses_to_guess_unknown(api: ApiClient):
    register(api)
    onboard(api)
    cid = new_conv(api, "teacher")
    data = say(api, cid, "How do I say photosynthesis?")
    assert "won't guess" in data["blocks"][0]["text"]
    assert not blocks(data, "arabic")


def test_teacher_grammar_question(api: ApiClient):
    register(api)
    onboard(api)
    cid = new_conv(api, "teacher")
    data = say(api, cid, "What's the difference between Emirati and MSA?")
    g = blocks(data, "grammar")
    assert g and g[0]["slug"] == "msa-vs-emirati"


def test_writing_examiner_separates_variants_errors_and_msa(api: ApiClient):
    register(api)
    onboard(api)
    cid = new_conv(api, "writing_examiner")
    data = say(api, cid, "أريد قهوه لو سمحت")
    items = blocks(data, "corrections")[0]["items"]
    types = {i["type"] for i in items}
    assert "msa" in types  # أريد → أبا
    assert "spelling_variant" in types  # قهوه is an accepted spelling of قهوة
    suggested = [b for b in blocks(data, "arabic") if b.get("label") == "Suggested version"]
    assert suggested and suggested[0]["arabic"].startswith("أبا")
    data = say(api, cid, "شحالكك")
    assert any(i["type"] == "spelling" for i in blocks(data, "corrections")[0]["items"])
    data = say(api, cid, "زلبطيقون")  # a made-up word: must be "can't verify", never guessed
    assert blocks(data, "corrections")[0]["items"][0]["type"] == "unverified"


def test_roleplay_hint_retry_and_model_answer(api: ApiClient):
    register(api)
    onboard(api)
    sc = next(s for s in api.get("/api/tutor/scenarios").json() if s["slug"] == "ordering-coffee")
    cid = new_conv(api, "roleplay", sc["id"])
    data = say(api, cid, "hint")
    assert data["blocks"][0]["text"].startswith("Hint")
    data = say(api, cid, "مرحبا")  # not what the step expects
    assert "Hint" in data["blocks"][0]["text"]
    data = say(api, cid, "مرحبا")  # second miss → model answer and advance
    assert any(b.get("label") == "Model answer" for b in blocks(data, "arabic"))
    conv = api.get(f"/api/tutor/conversations/{cid}").json()
    assert conv["state"]["step"] == 1
    say(api, cid, "لا خلاص")
    data = say(api, cid, "مشكور")
    assert any(e["type"] == "scenario_completed" for e in data["events"])


def test_roleplay_accepts_latin_script(api: ApiClient):
    register(api)
    onboard(api)
    sc = next(s for s in api.get("/api/tutor/scenarios").json() if s["slug"] == "ordering-coffee")
    cid = new_conv(api, "roleplay", sc["id"])
    say(api, cid, "aba gahwa law sama7t")
    assert api.get(f"/api/tutor/conversations/{cid}").json()["state"]["step"] == 1


def test_revision_coach_requires_premium_then_uses_mistakes(api: ApiClient, db: Session):
    from tests.test_learning_journey import correct_response, wrong_response

    register(api)
    onboard(api)
    assert api.post("/api/tutor/conversations", json={"mode": "revision_coach"}).status_code == 402
    api.post("/api/billing/dev/checkout", json={"plan": "premium"})
    lesson_id = api.get("/api/courses/emirati-arabic/path").json()["next_lesson_id"]
    s = api.post(f"/api/lessons/{lesson_id}/sessions").json()
    wrong_id = s["exercises"][0]["id"]
    api.post(
        f"/api/sessions/{s['session_id']}/attempts",
        json={"exercise_id": wrong_id, "response": wrong_response(db, wrong_id)},
    )
    conv = api.post("/api/tutor/conversations", json={"mode": "revision_coach"}).json()
    first_msg = conv["messages"][0]["data"]
    ex_block = blocks(first_msg, "exercise")[0]
    assert ex_block["exercise"]["id"] == wrong_id  # the mistake comes first
    total = ex_block["total"]
    data = say(api, conv["id"], response=correct_response(db, wrong_id))
    assert blocks(data, "grade")[0]["result"]["passed"]
    for _ in range(total - 1):
        nxt = blocks(data, "exercise")
        if not nxt:
            break
        data = say(api, conv["id"], response=correct_response(db, nxt[0]["exercise"]["id"]))
    assert any(e["type"] == "revision_completed" for e in data["events"])


def test_daily_tutor_limit(api: ApiClient, monkeypatch):
    register(api)
    onboard(api)
    monkeypatch.setattr(get_settings(), "free_tutor_messages_per_day", 2)
    cid = new_conv(api, "teacher")
    say(api, cid, "hello")
    say(api, cid, "hello")
    r = api.post(f"/api/tutor/conversations/{cid}/messages", json={"text": "hello"})
    assert r.status_code == 429


def test_validation_flags_and_rejects_unverified_arabic(db: Session):
    lex = get_lexicon(db, True)
    ok = validate_generated("You can say شحالك to a man, and reply بخير.", lex)
    assert ok.accepted and not ok.unverified
    bad = validate_generated("قل كيفك يا صاحبي العزيز اليوم بالتأكيد", lex)
    assert not bad.accepted and "unverified_arabic" in bad.reasons
    one_invented = validate_generated("وايد means very, e.g. زلبطيقون وايد.", lex)
    assert not one_invented.accepted and one_invented.unverified == ["زلبطيقون"]
    assert validate_generated("Final ة is sometimes written ه.", lex).accepted
    assert not validate_generated("As an AI language model I think…", lex).accepted


def test_llm_enrichment_is_validated_and_labelled(api: ApiClient):
    """With a (fake) local model available, its output is added only after lexicon validation."""
    register(api)
    onboard(api)
    cid = new_conv(api, "teacher")

    class FakeProvider:
        name, model = "ollama", "fake-model"

        def is_available(self):
            return True

        def generate(self, messages, **kw):
            assert any("Al Ramsa CONTEXT" in m.content for m in messages)  # grounded prompt
            return GenerationResult(
                "Use باچر when talking about plans, e.g. باچر الجمعة.", "ollama", "fake-model"
            )

    with patch("app.ai.tutor.get_provider", return_value=FakeProvider()):
        data = say(api, cid, "How do I say tomorrow?")
    llm = blocks(data, "llm")
    assert llm and llm[0]["model"] == "fake-model"
    assert data["provider"] == "aeai-baseline+ollama:fake-model"
    assert data["validation"]["accepted"]

    class BadProvider(FakeProvider):
        def generate(self, messages, **kw):
            return GenerationResult("قل كيفك يا صاحبي العزيز اليوم بالتأكيد والله", "ollama", "fake-model")

    with patch("app.ai.tutor.get_provider", return_value=BadProvider()):
        data = say(api, cid, "How do I say tomorrow?")
    assert not blocks(data, "llm") and data["provider"] == "aeai-baseline"
    assert blocks(data, "arabic")  # the deterministic answer is still delivered
