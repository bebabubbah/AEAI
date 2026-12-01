# Experiment 000: Al Ramsa baseline engine + optional local LLM

- **Date:** 2026-11-30
- **Engine:** `aeai-baseline` 0.1.0 (registry: origin `aeai-software`)
- **Optional LLM:** `qwen3.5:2b-q4_K_M` via Ollama (origin `third-party-open-weights`, not fine-tuned)
- **Data:** seeded curriculum (128 lexicon entries, 61 example sentences), **all `awaiting_review`**
- **Benchmark:** `ml/eval/benchmark.jsonl` (24 items)
- **Command:** `uv run python ../ml/eval/run_eval.py --llm` (from `backend/`)

## Results

| Task | Score |
|---|---|
| Latin/Arabizi → Arabic (dictionary) | 10/10 |
| Arabic → Latin (dictionary, incl. Arabic spelling variant) | 4/4 |
| Token classification (ok / spelling variant / MSA / misspelling / unverified) | 7/7 |
| Teacher lookup ("How do I say …") | 3/3 (after fixing an ambiguous item, see below) |
| LLM: output passes lexicon validation | 3/3 |
| LLM: output contains the expected Emirati form | 3/3 |

## Caveats: read before quoting these numbers

1. **In-domain only.** Benchmark items use words that exist in the lexicon. This measures
   that the engine works as designed (a regression test), **not** coverage of real-world Emirati Arabic.
   Unknown words are deliberately classified as `unverified` rather than guessed.
2. **First run flagged a benchmark bug, not an engine bug:** "thank you" returned شكرا where the item
   expected مشكور. Both are correct; the item now accepts either (`expected_any`).
3. **The LLM made a factual error that validation could not catch:** for "thank you" it added a
   spurious claim about ة/ه spelling. Word-level validation only checks that Arabic words exist in the
   lexicon; it cannot verify explanatory claims. This is why LLM text is shown in a separate,
   labelled "not AEAI-verified" block and the deterministic answer is always shown first.
4. The underlying curriculum is itself unreviewed. No result here implies native-speaker validation.

## Next

- Grow the benchmark with **out-of-lexicon** items and real learner errors (with consent).
- Add claim-level checks (e.g. forbid statements about spelling/grammar not present in the grounding).
- Only after native-speaker approval of a dataset: run `configs/lora-small.yaml` as experiment 001.

## Run 2: strict validation (same day)

A live in-app check showed the model inventing an example (“مستوى وايد (high level)”). The old
policy (reject only if > 50 % of the Arabic was unverifiable) let it through at exactly 50 %. Validation
is now **strict**: any Arabic word of two or more letters that isn't in the lexicon (or a lexicon MSA
equivalent) rejects the whole LLM block. The learner still gets the deterministic answer.

| | Run 1 (ratio policy) | Run 2 (strict) |
|---|---|---|
| LLM output accepted | 3/3 | 2/3 |
| Rejected outputs | — | qa-03: model misspelt وايد as “يايد” |

The model is non-deterministic, so the counts vary between runs. The point is that invented or misspelt
Arabic is now blocked rather than shown.

## Update (2026-12-01): lexicon grows from 149 to 1,399 entries

After importing 1,250 entries from Gahwa (CAMeL Lab, NYU Abu Dhabi, MIT licence):

- كمبيوتر is now a known word (it is in Gahwa), so the "must not guess" benchmark item now uses a made-up word.
  Two Gahwa items were added (cl-08, cl-09). Baseline score: see `run_eval.py` output, 100 % on all tasks.
- **A trade-off to keep in mind:** a larger lexicon makes word-level LLM validation *more permissive*. Real words
  combined into an unnatural phrase (e.g. "مستوى وايد" for "high level") now pass, because every word exists.
  Phrase-level / claim-level checks remain on the roadmap.
- Spelling suggestions ("did you mean …?") deliberately use only hand-written curriculum vocabulary, so learners
  are not pointed to rare imported verbs.
