# Al Ramsa architecture

```
Browser (Next.js app, React client components)
   │  same-origin /api/*  (httpOnly session cookie + double-submit CSRF header)
   ▼
Next.js server ── rewrite ──► FastAPI (backend/app)
                                ├── api/routes      auth · me · learn · progress · language · tutor · billing · media · admin · org
                                ├── services        grading · writing · progress · entitlements · content · accounts · storage · audit
                                ├── language        arabic · latin · lexicon           (the language engine)
                                ├── ai              tutor · providers · validation · prompts · speech (interfaces)
                                └── content         curriculum JSON + seed loader
                                      │
                                      ▼
                                 PostgreSQL 16  (Alembic migrations)        local disk media (var/media)
```

## Key decisions

| Decision | Why |
|---|---|
| **FastAPI and SQLAlchemy 2** | Typed, fast to develop, and Pydantic validation on every request. |
| **Server-side sessions** (opaque token in an httpOnly, SameSite=Lax cookie; only the SHA-256 hash is stored) instead of JWT | Real logout and revocation: password change and reset sign out other devices, and deactivating a user kills their sessions. |
| **Double-submit CSRF** (`aeai_csrf` cookie echoed in the `X-CSRF-Token` header) | Defence in depth for cookie-authenticated mutations. |
| **Same-origin `/api` rewrite** in Next.js | No cross-site cookies, and it works the same in Docker and locally. |
| **Argon2id** password hashing, with timing equalisation for unknown emails | Current best practice, and prevents account enumeration. |
| **Client-rendered app behind Suspense** | With Next 16 Cache Components, session-dependent UI streams in behind a boundary; marketing and auth pages prerender statically. |
| **Translations stored as `{lang: text}` JSON** on content | New explanation languages need no schema change. |
| **An editorial `status` on every language-bearing row** | Unverified Emirati Arabic is never presented as reviewed. Editing approved or published language automatically returns it for review. |
| **An XP ledger (`xp_events`)** rather than counters | Daily goals, weekly charts, streaks (in the learner's time zone) and totals are all derived from recorded activity. |
| **Deterministic grading** | Reproducible, auditable and free. An LLM never grades structured exercises. |
| **PostgreSQL for tests too** | Tests run the real migrations, so migration drift is caught (`test_migrations.py`). |

## Data model (main tables)

- **Identity:** `users`, `profiles`, `user_preferences`, `auth_sessions`, `password_reset_tokens`
- **Curriculum:** `courses` → `levels` → `units` → `lessons`, plus `vocabulary_items` (the lexicon, with Latin and Arabic spelling variants and MSA equivalents), `lesson_vocabulary`, `example_sentences`, `grammar_topics`, `lesson_grammar`, `exercises` (a public `payload` and a private `grading` config), `exercise_answers` (canonical / accepted / spelling_variant / known_error), `audio_assets` (licence, consent and speaker label), `roleplay_scenarios`
- **Learning:** `lesson_progress`, `lesson_sessions`, `exercise_attempts`, `xp_events`, `streaks`, `achievements`, `user_achievements`, `review_items` (Leitner boxes), `user_weaknesses` (per-skill error statistics)
- **Tutor:** `tutor_conversations` (mode plus engine `state`), `tutor_messages` (structured `data` blocks with provenance)
- **Governance and business:** `content_reviews`, `audit_logs`, `subscriptions` (`is_development` flag), `organizations`, `organization_members`

## Learning flow

1. A lesson unlocks once the previous lesson is complete. Placement unlocks earlier levels. Premium lessons are gated by entitlement, and staff can see everything.
2. Starting a lesson creates a `lesson_session` with that lesson's visible exercises.
3. Each attempt is graded server-side. First attempts drive score, XP, weakness statistics and the review schedule.
4. Wrong answers are re-queued client-side until answered correctly.
5. Completion awards the lesson bonus, updates best score, checks achievements, and returns a mistakes review.

## Security summary

- Input validation through Pydantic on every request (`extra="forbid"`), with role checks via dependencies.
- Rate limiting on login, registration and password reset. This is in-process; it needs Redis when scaling out.
- Answer keys and grading configuration never reach learner endpoints (this is tested).
- Ownership checks on sessions, conversations and attempts.
- Production guards: with `AEAI_ENV=production` the API refuses to start unless cookies are Secure, the database is not the local development one, and `AEAI_FRONTEND_URL` is https. API docs are disabled in production.
- Behind the Vercel proxy, `AEAI_TRUST_PROXY_HEADERS=true` makes rate limits use the learner's IP from `X-Forwarded-For`.
- Audio uploads are checked by magic bytes and size, and require confirmed consent. Files are served only through an authenticated route.
- Security headers on both the frontend and the API.

## Internationalisation

- The interface language (`src/lib/i18n.ts` catalogues with a text direction per locale), the explanation language (`{lang: text}` content maps, with fallback to English) and the target language (always Emirati Arabic) are independent settings.
- Arabic is always rendered with `lang="ar" dir="rtl"`, Arabic-specific fonts (Noto Naskh Arabic and IBM Plex Sans Arabic) and `<bdi>` isolation inside mixed text. Inputs use `dir="auto"`. Logical CSS properties (`ps-`, `ms-`, `text-start`) keep the layout ready for an RTL interface.
