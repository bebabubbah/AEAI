# Al Ramsa model development

This directory holds Al Ramsa's language-intelligence research: datasets, preprocessing,
evaluation and model configuration. **Nothing here is required to run the product.**
The app works with the deterministic Al Ramsa baseline tutor alone.

## What "Al Ramsa's own AI" means today: be precise

| # | Category | Status in this repo |
|---|----------|---------------------|
| 1 | **Al Ramsa software & tutoring system**: lexicon, Arabic/Arabizi normalisation, dictionary-first transliteration, deterministic grading, writing analyser, scripted scenario engine, retrieval, output validation | **Built, ours.** Lives in `backend/app/language`, `backend/app/services`, `backend/app/ai`. Registered as `aeai-baseline`. |
| 2 | **Open-weight models used for local inference** (e.g. Qwen via Ollama) | **Optional integration only.** Third-party weights, not trained or modified by Al Ramsa. Output is always validated against the lexicon. |
| 3 | **Models fine-tuned on approved Emirati Arabic data** | **Not done yet.** `configs/lora-small.yaml` is a plan, not a result. Requires a native-speaker-reviewed dataset first. |
| 4 | **A model trained from random initialisation** | **Not done, not claimed.** Not realistic on the current hardware; would require a large licensed corpus. |

`registry/models.json` is the source of truth for which model is which.

## Data principles

- Only content with review status `approved`/`published` is eligible for training by default.
  Unreviewed content can be exported for *experiments* only with `--include-unreviewed`,
  and every record carries its `review_status` so it can be filtered out later.
- Every record carries **provenance and licence** metadata (`datasets/schema.json`).
- Audio and speaker data require recorded consent (`audio_assets.consent_confirmed`).

## Workflow

```bash
cd ml
# 1. Export curriculum data from the database to JSONL (approved only by default)
uv run --project ../backend python scripts/export_curriculum.py --out datasets/curriculum.jsonl --include-unreviewed
# 2. Clean, deduplicate and split deterministically
uv run --project ../backend python scripts/preprocess.py datasets/curriculum.jsonl --out datasets/processed
# 3. Evaluate the Al Ramsa language engine (and optionally a local LLM) on the benchmark
uv run --project ../backend python eval/run_eval.py
uv run --project ../backend python eval/run_eval.py --llm   # needs Ollama running
```

Results go in `experiments/` (one markdown file per experiment).

## Hardware notes

Development machine: 8 GB RAM MacBook. Suitable for: dictionary/rule engine work, evaluation,
small-model inference (≤ 3B, 4-bit), and *possibly* tiny LoRA experiments with MLX. Not suitable
for full fine-tuning or pre-training.
