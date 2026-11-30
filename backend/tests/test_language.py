"""Arabic normalisation, Latin/Arabizi comparison and dictionary-based transliteration."""

from app.language import arabic as ar
from app.language import latin as la
from app.language.lexicon import LexEntry, Lexicon


def lex() -> Lexicon:
    return Lexicon(
        [
            LexEntry(
                1,
                "vocab",
                "شحالك",
                "shḥālak",
                {"en": "how are you? (m)"},
                "awaiting_review",
                transliteration_variants=["sh7alak"],
                msa_equivalent="كيف حالك",
            ),
            LexEntry(2, "vocab", "وايد", "wāyid", {"en": "very / a lot"}, "published", msa_equivalent="جدا"),
            LexEntry(3, "vocab", "صباح الخير", "ṣabāḥ il-khēr", {"en": "good morning"}, "published"),
            LexEntry(
                4, "vocab", "زين", "zēn", {"en": "good"}, "published", transliteration_variants=["zain"]
            ),
            LexEntry(5, "vocab", "باچر", "bāchir", {"en": "tomorrow"}, "published", arabic_variants=["باكر"]),
            LexEntry(6, "vocab", "شمس", "shams", {"en": "sun"}, "published"),
            LexEntry(
                7,
                "vocab",
                "إن شاء الله",
                "in shāʾ allāh",
                {"en": "God willing"},
                "published",
                transliteration_variants=["inshallah"],
            ),
        ]
    )


# ------------------------------------------------------------------ Arabic


def test_strict_normalisation_ignores_diacritics_tatweel_and_punctuation():
    assert ar.strict_normalize("شَحالَك؟") == "شحالك"
    assert ar.strict_normalize("شحـــالك") == "شحالك"
    assert ar.strict_normalize("  صباح   الخير! ") == "صباح الخير"


def test_keyboard_codepoint_variants_are_identical():
    # Persian yeh / keheh typed on some keyboards
    assert ar.strict_normalize("زیک") == ar.strict_normalize("زيك")


def test_orthographic_variants_are_spelling_variants_not_exact():
    cmp = ar.compare("اسمي ساره", "اسمي سارة")
    assert not cmp.exact and cmp.variant
    assert "taa_marbuta" in cmp.reasons
    cmp = ar.compare("انت", "أنت")
    assert cmp.variant and "hamza_on_alef" in cmp.reasons
    cmp = ar.compare("باكر", "باچر")
    assert cmp.variant and "gulf_letter" in cmp.reasons


def test_different_words_are_not_variants():
    cmp = ar.compare("شحالج", "شحالك")  # feminine vs masculine: a grammatical difference
    assert not cmp.exact and not cmp.variant


def test_near_miss_detection():
    assert ar.is_near_miss("شحلك", "شحالك")
    assert not ar.is_near_miss("قهوة", "شحالك")


def test_script_detection():
    assert ar.detect_script("شحالك") == "ar"
    assert ar.detect_script("sh7alak") == "latn"
    assert ar.detect_script("123 !") == "none"


# ------------------------------------------------------------------ Latin


def test_plain_normalisation_drops_scholarly_marks():
    assert la.plain_normalize("Shḥālak?") == "shhalak"
    assert la.plain_normalize("ʿashara") == "ashara"


def test_skeleton_accepts_common_variants():
    groups = [
        ["zēn", "zain", "zein", "zayn", "zeen"],
        ["shḥālak", "sh7alak", "shhalak", "Shhaalak"],
        ["ṣabāḥ il-khēr", "sabah el kheir", "9aba7 al5air", "sabah alkhair"],
        ["wāyid", "wayid", "waayed", "wayed"],
    ]
    for g in groups:
        assert len({la.skeleton(x) for x in g}) == 1, g


def test_skeleton_keeps_meaningful_differences():
    assert la.skeleton("shḥālak") != la.skeleton("shḥālich")  # gender
    assert la.skeleton("gahwa") != la.skeleton("kahwa")


def test_compact_skeleton_ignores_word_boundaries():
    assert la.compact_skeleton("in shāʾ allāh") == la.compact_skeleton("inshallah")


def test_english_normalisation():
    assert la.english_normalize("It's very expensive!") == "it is very expensive"


# ------------------------------------------------------------------ lexicon conversion


def test_arabic_to_latin_uses_dictionary_first():
    conv = lex().arabic_to_latin("صباح الخير")
    assert conv.output == "ṣabāḥ il-khēr"
    assert conv.segments[0].method == "phrase"
    assert conv.fully_from_dictionary


def test_arabic_to_latin_handles_clitics_and_sun_letters():
    conv = lex().arabic_to_latin("الشمس")
    assert conv.output == "ish-shams"
    assert conv.segments[0].method == "lexicon+clitic"


def test_unknown_words_are_flagged_as_rule_based():
    conv = lex().arabic_to_latin("كتاب")
    assert conv.segments[0].method == "rule"
    assert conv.segments[0].confidence == "low"
    assert not conv.fully_from_dictionary


def test_latin_to_arabic_accepts_arabizi_and_variants():
    lx = lex()
    assert lx.latin_to_arabic("sh7alak").output == "شحالك"
    assert lx.latin_to_arabic("zain").output == "زين"
    assert lx.latin_to_arabic("inshallah").output == "إن شاء الله"
    assert lx.latin_to_arabic("sabah el kheir wayed").output == "صباح الخير وايد"


def test_arabic_spelling_variants_resolve_to_entry():
    lx = lex()
    assert lx.lookup_arabic("باكر").id == 5
    assert lx.lookup_arabic("بَاچِر").id == 5


def test_msa_lookup():
    hits = lex().lookup_msa("كيف حالك")
    assert hits and hits[0].arabic == "شحالك"


def test_search_by_english_gloss():
    results = lex().search("tomorrow")
    assert results and results[0].arabic == "باچر"
