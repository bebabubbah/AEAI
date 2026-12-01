# Al Ramsa: Emirati Arabic, made accessible

Al Ramsa is a **prototype concept** of an Emirati Arabic learning app, prepared to present to Al Ramsa Institute (معهد الرمسة). It is not an official Al Ramsa product until the institute approves it. It has two core experiences:

1. **A structured course.** It has levels, units and lessons with 12 exercise types, all graded deterministically. Progress, XP, streaks, achievements and spaced review are tracked from real activity.
2. **The Al Ramsa Tutor.** It has five modes: Conversation, Teacher, Writing Examiner, Roleplay and Revision Coach. It runs on Al Ramsa's own curriculum-grounded engine and needs **no paid AI API and no API key**. A local LLM through Ollama is optional.

Learners can work in **Arabic script, Latin transliteration, or both**. The engine accepts real-world spellings: `شحالك`, `shḥālak`, `shhalak` and `sh7alak` are all recognised. It distinguishes spelling variants from genuine mistakes.

> **Content status.** The bundled curriculum (16 lessons, 149 hand-written lexicon entries, 11 tutor scenarios) plus **1,250 words imported from [Gahwa](https://github.com/CAMeL-Lab/Gahwa)** (an MIT-licensed Emirati Arabic lexicon by CAMeL Lab, NYU Abu Dhabi; see `THIRD_PARTY_NOTICES.md`) was drafted by the engineering team. It is seeded with status `awaiting_review` and has **not** been verified by native Emirati speakers. The UI badges it as such. Use the built-in review workflow before publishing.

---

## Repository layout

```
backend/    FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL     (API, language engine, tutor)
  app/language/   Arabic + Arabizi normalisation, lexicon, transliteration
  app/services/   grading, writing analysis, progress/gamification, entitlements, content
  app/ai/         tutor engine, inference providers (none | ollama), validation, prompts
  app/content/    curriculum JSON + idempotent seed loader
  alembic/        migrations
  tests/          74 pytest tests (real PostgreSQL)
frontend/   Next.js 16 · React 19 · TypeScript · Tailwind CSS 4
  src/app/        routes (learner app, auth, admin studio)
  src/components/ design system, exercise engine UI, audio, Arabic keyboard
  src/test/       Vitest component/unit tests
  e2e/            Playwright end-to-end tests (full learner journey, mobile layout)
ml/         datasets schema, export/preprocess scripts, benchmark, model registry, experiments
docs/       architecture, AI architecture, content guide, limitations & roadmap
docker-compose.yml · .env.example
```

## 1. Install dependencies

You need:

- **Python 3.12+** and **[uv](https://docs.astral.sh/uv/)** (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- **Node.js 20+** (developed on Node 24)
- **PostgreSQL 16** (macOS: `brew install postgresql@16 && brew services start postgresql@16`)
- *Optional:* **Docker Desktop**, to run everything with Compose
- *Optional:* **[Ollama](https://ollama.com)**, for local LLM enrichment

```bash
cd backend && uv sync && cd ..
cd frontend && npm install && cd ..
```

## 2. Configure

```bash
cp .env.example .env
```

Defaults work for local development. See `.env.example` for every option.

## 3. Initialise the database

```bash
# create the role and database (once)
createuser -s aeai && psql -d postgres -c "ALTER USER aeai WITH PASSWORD 'aeai_dev_password';"
createdb -O aeai aeai
createdb -O aeai aeai_test          # used by the backend test suite

cd backend
uv run alembic upgrade head         # apply migrations
uv run python -m app.cli seed       # load curriculum, scenarios and achievements (idempotent)
```

## 4. Create an administrator

```bash
cd backend
uv run python -m app.cli create-admin --email you@example.com --name "Your Name"   # prompts for a password
# other roles:
uv run python -m app.cli set-role --email reviewer@example.com --role language_reviewer
```

Roles: `student`, `content_editor` (create and edit, submit for review), `language_reviewer` (also approve, reject and publish), and `admin` (also users and organisations).

## 5. Launch

In two terminals:

```bash
cd backend  && uv run uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev            # or: npm run build && npm start
```

Open **http://localhost:3000**. The frontend proxies `/api/*` to the backend, so the session cookie stays same-origin. API docs (development only) are at http://localhost:8000/api/docs.

**Password reset in development.** Reset emails aren't sent; they're written to `backend/var/outbox/*.eml` and logged to the backend console. Configure `AEAI_EMAIL_BACKEND=smtp` to send them for real.

### Or with Docker

```bash
cp .env.example .env
docker compose up --build             # http://localhost:3000
docker compose exec api python -m app.cli create-admin --email you@example.com
```

The API container runs migrations and the seed on start. *(The Compose file is validated with `docker compose config`. Images were not built during development because the Docker daemon wasn't running on the build machine; the local workflow above is what was tested.)*

## 6. Add content

Choose either route:

- **Admin studio** (`/admin`). Create units and lessons, edit lesson text, attach lexicon entries, add example sentences, and create exercises with full answer keys. Answer keys support canonical answers, accepted alternatives, spelling variants and known errors with feedback. Use **Test grading** to check a response against the key, upload consented native-speaker audio, and move content through **draft → awaiting review → approved → published**. Every change is written to the audit log.
- **JSON files** (`backend/app/content/`). Add lessons to `curriculum/lessons_*.json` and reference them from `course.json`, then run `uv run python -m app.cli seed`. Add `--update` to resync existing rows; progress is preserved.

See **[docs/content-guide.md](docs/content-guide.md)** for the lesson format, the exercise types and the transliteration conventions.

Learners only see `published` content, plus `approved`/`awaiting_review` content while `AEAI_PREVIEW_UNREVIEWED_CONTENT=true`, which is clearly badged.

## 7. Optional: local AI inference (Ollama)

```bash
ollama pull qwen3.5:2b-q4_K_M        # any small instruct model works; ~2 GB
# in .env:
AEAI_AI_PROVIDER=ollama
AEAI_OLLAMA_MODEL=qwen3.5:2b-q4_K_M
```

Restart the backend. The tutor then adds a short explanation from the local model in the Teacher, Writing Examiner and Conversation modes. The prompt is grounded in Al Ramsa curriculum data, and the output is validated against the lexicon. It is shown in a separately labelled "not Al Ramsa-verified" block, and rejected entirely if it uses any Arabic word that isn't in the Al Ramsa lexicon. **The model is third-party open weights; Al Ramsa has not trained it.** If Ollama is stopped, the tutor keeps working on the baseline engine. See [docs/ai-architecture.md](docs/ai-architecture.md).

## 8. Run tests and checks

```bash
# Backend: lint, types, tests (uses the aeai_test database; set AEAI_TEST_DATABASE_URL to override)
cd backend
uv run ruff check app tests && uv run ruff format --check app tests
uv run mypy app
uv run pytest
uv run alembic check                  # models and migrations in sync

# Frontend
cd frontend
npm run typecheck && npm run lint && npm test && npm run build

# End-to-end (needs both servers running on :8000 and :3000)
npx playwright install chromium       # once
npm run e2e

# Language engine benchmark (from backend/)
uv run python ../ml/eval/run_eval.py          # add --llm to include Ollama
```

## Deploying

See **[DEPLOYMENT.md](DEPLOYMENT.md)** for Vercel (frontend) + Railway (API + PostgreSQL).

## Documentation

- [Architecture](docs/architecture.md)
- [AI architecture](docs/ai-architecture.md)
- [Content guide](docs/content-guide.md)
- [Known limitations & roadmap](docs/limitations-and-roadmap.md)
- [Model development](ml/README.md)
