# Known limitations & roadmap

## What is complete and tested

- Registration, login, logout, password reset (console/SMTP email), password change, profile, preferences, account deletion.
- Onboarding (seven questions) and a deterministic placement test.
- Course path with sequential unlocking and placement; lesson pages with vocabulary, examples, grammar and script toggle.
- All 12 exercise types with deterministic grading, accepted variants, spelling variants, known-error feedback, hints, retries and a corrections review.
- XP ledger, daily goal, time-zone-aware streaks, achievements, weekly chart, spaced review (Leitner), and weakness tracking.
- Writing lab (analyser and bidirectional converter) with an on-screen Arabic keyboard.
- Tutor: all five modes, 9 roleplay scenarios and 2 conversation topics, optional Ollama enrichment with validation.
- Admin studio: curriculum CRUD, lexicon, exercise editor with test grading, review queue with cascade, consented audio upload, users and roles, organisations, analytics, audit log.
- Freemium entitlements with development-mode billing; institutional organisations with a teacher report.
- **Verification run:**
  - Backend: 74 pytest tests, ruff, mypy, alembic check.
  - Frontend: tsc, ESLint, 13 Vitest tests, production build.
  - Playwright: the full 12-step learner journey and the mobile layout.

## Known limitations

1. **Curriculum is unverified and small.** It has 15 lessons, mostly Beginner. Upper Intermediate and Advanced have only defined outcomes. Every item is `awaiting_review`. Some forms are uncertain and need a native reviewer first, for example يدي, دياي, سمچ, چاي/شاي, and يزاك الله خير.
2. **No native audio is bundled.** Learners see a browser speech-synthesis preview where an Arabic voice exists, clearly labelled as not a native speaker. That voice is usually MSA-accented.
3. **No speech recognition or pronunciation scoring** (by design, until a reliable self-hosted engine exists). Record-and-compare is self-assessment only.
4. **Tutor understanding is pattern-based.** Free-form conversation outside scripted scenarios is limited without the optional LLM. Even with the LLM, explanatory claims are not fact-checked: only Arabic words are validated (see ml/experiments/000).
5. **Writing analysis is lexical.** It does not yet check agreement, verb conjugation or word order beyond the curriculum examples. Proper nouns appear as "unverified".
6. **Only English is available** as interface and explanation language. The architecture supports more.
7. **No real payment provider.** Development billing never takes money and is labelled everywhere.
8. **Operational:** rate limiting is in-process; media is on local disk; no email verification on signup; no review reminder emails (reminders are in-app only); no admin 2FA.
9. **Docker images not built** on the development machine (the daemon wasn't running). Compose config is validated.
10. **Content edit side-effect:** editing published language returns it to review, which hides it from learners when preview mode is off. Content versioning would fix this.

11. **Imported vocabulary (1,250 Gahwa words) isn't hand-checked.** Transliterations are machine-generated, some glosses combine different meanings of the same spelling, and a larger lexicon makes word-level validation of LLM text more permissive (real words in an unnatural combination pass).

## Roadmap

**Near term**

- Native-speaker review of all seed content.
- Record and attach consented audio.
- Complete Elementary and Intermediate.
- Email verification and review reminders.
- Redis rate limiting and S3-compatible media storage.

**Product**

- Interface and explanations in Arabic (RTL interface), Hindi, Urdu, Tagalog and French.
- Native iOS and Android apps using the same API.
- Stripe (or regional) payments behind the existing `Subscription` abstraction.
- Organisation self-service and class management.

**Language intelligence**

- Grow the lexicon with reviewed regional and generational variants.
- Context-sensitive transliteration.
- Grammar-aware writing checks: gender agreement, mā/mub, verb forms.
- Out-of-lexicon benchmark and learner-error corpus (with consent).
- Claim-level validation of LLM explanations.

**Models**

- Experiment 001: LoRA on an approved dataset (`ml/configs/lora-small.yaml`).
- Self-hosted whisper.cpp ASR fine-tuned on consented Emirati speech, then pronunciation feedback.
- Long-term: evaluate whether an Al Ramsa-trained model is justified by data volume and quality.
