# Content guide

## Review workflow

`draft` → *submit* → `awaiting_review` → *approve* → `approved` → *publish* → `published`

A reviewer can *reject* content, with a required comment, and it returns to the editor for resubmission. Approving a lesson "with contents" applies the same decision to its vocabulary, examples and exercises.

Editing the language fields of approved or published content (Arabic, transliteration, translations, payload, answers and so on) **automatically returns it to `awaiting_review`**, and the change is logged.

## Al Ramsa transliteration scheme

| Arabic | Al Ramsa | Common alternatives the engine accepts |
|---|---|---|
| ح | ḥ | h, 7 |
| ع | ʿ | 3, ', (omitted) |
| خ | kh | 5 |
| غ | gh | gh, 8 |
| ء | ʾ | 2, ', (omitted) |
| ط ص ض ظ | ṭ ṣ ḍ ẓ | 6/t, 9/s, d, z/dh |
| ق (Emirati) | g | q (record it as a variant when common) |
| چ / Emirati ك | ch | ch |
| Long vowels | ā ī ū ē ō | aa, ee/i, oo/u/ou, ai/ei/ay, aw/ow |
| Article | il- (assimilated: ish-, is-, in-…) | al, el, l, attached or separate |

Always record **genuinely different** spellings as variants (for example `chai` for شاي), because the skeleton deliberately won't merge them.

## Lesson JSON (`backend/app/content/curriculum/lessons_*.json`)

```jsonc
{
  "slug": "greetings", "title": "Greetings", "description": "…",
  "objectives": ["…"], "notes": "Markdown…", "difficulty": 1, "minutes": 6, "xp": 20, "free": true,
  "grammar": ["greeting-pairs"],
  "vocabulary": [{ "ar": "صباح الخير", "tr": "ṣabāḥ il-khēr", "trv": ["sabah el kheir"], "arv": [], "en": "good morning",
                   "pos": "phrase", "msa": null, "note": null, "gender": null, "tags": ["greetings"] }],
  "examples": [{ "ar": "صباح الخير!", "tr": "ṣabāḥ il-khēr!", "en": "Good morning!", "sp": "A" }],
  "exercises": [ /* see below */ ],
  "generate": ["matching", "meaning_choice", "transliteration_spelling", "arabic_spelling", "listening"]
}
```

The `generate` list adds drills derived deterministically from the lesson vocabulary.

## Exercise types

| type | payload (public) | answer key / grading (private) | learner response |
|---|---|---|---|
| multiple_choice | `question`, `options[{id,text,latn}]` | canonical/accepted = option id (script `id`); known_error ids get feedback | `{option_id}` |
| grammar | as choice (`answer_format:"choice"`) or text | as above / text answers | `{option_id}` or `{text}` |
| listening | `audio_text` or audio asset, `question`, `options` | option id | `{option_id}` |
| translation | `source{text,script,latn?}`, `target: en\|emirati` | text answers in `ar`, `latn` or `en` | `{text}` |
| fill_blank | `sentence{ar,latn}`, `translation` | missing word(s) | `{text}` |
| arabic_spelling | `prompt{latn,en}` | `ar` answers (+ spelling variants) | `{text}` |
| transliteration_spelling | `prompt{ar,en}` | `latn` answers (+ variants) | `{text}` |
| word_order | `tiles[]`, `translation` | full sentence(s) using only tiles | `{tokens[]}` |
| sentence_construction | `tiles[]` incl. distractors | as above | `{tokens[]}` |
| matching | `left[{id,text}]`, `right[{id,text}]` | `grading.pairs{left:right}` | `{pairs}` |
| conversation_response | `context[{speaker,ar,latn,en}]`, `task` | text answers, or `grading.rubric` | `{text}` |
| writing | `task`, `suggested_words` | `grading.rubric[{id,description,patterns,required}]`, `min_words` | `{text}` |

**Answer kinds:**

- `canonical`: the model answer, shown in feedback.
- `accepted`: equally correct.
- `spelling_variant`: correct, with a spelling note.
- `known_error`: a common mistake, with targeted feedback.

If a key answer is in Arabic and the learner types Latin (or the reverse), the grader compares against the dictionary transliteration, but only when every word is in the lexicon.

## Audio

Upload only recordings made **with informed consent** and usage rights. Use pseudonymous speaker labels. Recordings start as `awaiting_review`. Attach a recording to a vocabulary item, example or exercise at upload time.

## Imported lexicon (Gahwa)

`backend/app/content/lexicon/gahwa.json` holds 1,250 entries selected from **Gahwa v1.1**, an Emirati Arabic
computational lexicon by CAMeL Lab, NYU Abu Dhabi (MIT licence; see `THIRD_PARTY_NOTICES.md`). These words aren't
attached to lessons. They appear in **Practice → Vocabulary**, and the tutor and writing checker use them.

- Regenerate: download Gahwa, then from `backend/` run
  `uv run python ../ml/scripts/import_gahwa.py <Gahwa-v1.1.tsv> --limit 1250` and `uv run python -m app.cli seed`.
  The output is deterministic.
- Selection is conservative: content words only. It skips spellings that collide with function words or with the
  MSA forms the writing checker uses (for example هَلّ "appear" vs the question word هل), homographs with conflicting
  parts of speech, words already in lessons, proper nouns, and offensive or sectarian glosses. Dialect-specific
  words are ranked first.
- Entries are tagged `source:gahwa` (plus `gahwa-lexicon`, a part-of-speech tag, and `emirati-specific`) and seeded as
  `awaiting_review`. **Transliterations are generated automatically from Gahwa's diacritics and are approximate.**
- Known source quirks to review: some glosses merge homographs (e.g. حنة shows "curvature" next to henna), and verbs are
  listed in the past-tense "he" form.
- "Did you mean …?" spelling suggestions use only hand-written lesson vocabulary, and search ranks lesson words above
  imported ones.
