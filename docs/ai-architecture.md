# Al Ramsa AI architecture

## Principle

The tutor is a **language teacher built from Al Ramsa's own data and rules**. An LLM is an optional addition for prose. It is never the source of language facts and never grades structured answers.

## Pipeline (per learner turn)

```
learner text / exercise response
  │
  ├─ 1. Language analysis       app/language + app/services/writing.py
  │      script detection · strict/loose Arabic normalisation · Arabizi skeletons
  │      greedy phrase segmentation against the lexicon · clitic stripping (و ب ف ل ال)
  │      per-token verdict: ok | spelling_variant | msa | misspelled | unverified
  │
  ├─ 2. Retrieval                lexicon search (Arabic / Latin / English gloss), grammar topics, scenarios
  │
  ├─ 3. Mode policy              app/ai/tutor.py
  │      Teacher        intent patterns ("how do I say", "what does X mean", MSA, grammar keywords)
  │      Writing        corrections + a suggested version built only from lexicon substitutions
  │      Roleplay/Conv. scripted scenario state machine; pattern-matched replies in both scripts;
  │                     hint → retry → model answer; English questions answered mid-scene
  │      Revision coach weakness ranking + recent mistakes → exercise queue graded deterministically
  │
  ├─ 4. Optional LLM enrichment  app/ai/providers (none | ollama), app/ai/prompts.py
  │      grounded prompt = tutor rules + learner level/script + retrieved entries + deterministic answer
  │
  ├─ 5. Validation               app/ai/validation.py
  │      every Arabic word checked against the lexicon (with clitics); banned patterns;
  │      reject the output if it contains ANY Arabic word not in the lexicon (single letters excepted); invented examples never reach learners
  │
  └─ 6. Structured reply         blocks (text, arabic, lexicon, grammar, corrections, scenario, exercise,
                                  grade, notice, llm) + grounding ids + provider + validation report
```

## Honesty guarantees (all tested in `backend/tests/test_tutor.py`)

- Unknown phrases get "I won't guess", not an invented translation.
- Words not in the lexicon are labelled **unverified**, never "wrong".
- Content awaiting native-speaker review carries a notice.
- LLM text appears in a separate block naming the model, marked not Al Ramsa-verified.
- If the LLM is offline or its output fails validation, the deterministic answer is still delivered.
- Internal provider details are shown only to staff.

## Transliteration engine (dictionary first)

1. Phrase and word lookup against all recorded spellings (`transliteration_variants`, `arabic_variants`).
2. Prefix analysis with sun-letter assimilation (`الشمس` → `ish-shams`).
3. Rule-based fallback, **flagged** `method: rule, confidence: low`. Arabic script omits short vowels and Arabizi has no standard, so this output is labelled approximate in the UI.

Latin comparison has three levels:

- `plain`: case and diacritics removed.
- `skeleton`: folds Arabizi digits (7/3/5/6/9/2), vowel spellings (ē/ee/ei/ai, ō/oo/ou/aw), doubled letters, dh/th, article forms, and ʿayn dropping.
- `compact`: spaces removed (`in shāʾ allāh` = `inshallah`).

Distinctions that carry meaning, such as gender (`-ak`/`-ich`) and g/k, are deliberately **not** folded.

## Swapping providers

Implement `InferenceProvider` (`is_available()`, `generate(messages)`) and register it in `app/ai/providers/__init__.py`. A future Al Ramsa fine-tuned model served by llama.cpp, MLX or vLLM plugs in here without changes elsewhere.

## Speech

`app/ai/speech/base.py` defines `SpeechRecognizer` and `PronunciationAssessor` interfaces. **Neither is implemented.** Al Ramsa does not fabricate recognition or pronunciation scores. Today the frontend offers record-and-compare self-assessment: the recording stays in the browser and nothing is scored. The planned engine is self-hosted whisper.cpp fine-tuned on consented Emirati recordings.

## Model provenance

See `ml/registry/models.json` and `ml/README.md`. Four categories are kept distinct:

1. Al Ramsa software (built).
2. Third-party open weights used for inference (optional).
3. Al Ramsa fine-tuned models (none yet).
4. A model trained from scratch (none, not claimed).
