# Deploying Al Ramsa (Vercel + Railway)

This guide publishes the Al Ramsa prototype at a public link you can share with testers.

```
 Learner's browser ──https──▶  Vercel  (frontend: Next.js, folder frontend/)
                                 │  /api/*  is proxied server-side (rewrite)
                                 ▼
                               Railway (API: FastAPI in Docker, folder backend/)
                                 │
                                 ▼
                               Railway PostgreSQL         Railway volume /app/var (uploaded audio)
```

**Why it's wired this way.** The browser only ever talks to the Vercel domain. Vercel forwards `/api/*` to Railway, so the login cookie is first-party and there are no cross-site cookie or CORS problems on mobile Safari. You only need to tell Vercel where the API is (`AEAI_API_URL`), and tell the API what the public site URL is (`AEAI_FRONTEND_URL`).

Expect about **30–45 minutes** the first time.

> **Live deployment (2 Dec 2026):** frontend https://alramsa-prototype.vercel.app · API https://api-production-70ae33a8.up.railway.app
> (Railway project `alramsa-prototype`, services `api` + `Postgres`, volume `api-volume` at `/app/var`; Vercel project `alramsa-prototype`).
>
> Lessons from the first real deploy, already reflected in the code:
> - Railway **ignored `railway.json`** for a CLI upload (no pre-deploy step, no health check). The Docker image therefore
>   runs `python -m app.cli predeploy` (migrations + seed, idempotent) **on start**, before Uvicorn. This works on any host.
> - Railway volumes are root-owned, so the `api` service sets **`RAILWAY_RUN_UID=0`** to allow writing uploaded audio to `/app/var`.
> - A Vercel project created from the CLI had **no framework set** and served 404s. `frontend/vercel.json` now pins `"framework": "nextjs"`.
> - Behind the Vercel proxy, the API sees Vercel's IP addresses rather than each visitor's, so per-IP rate limits are shared
>   across a few buckets. That's fine for a pilot; before a wide launch, pass a signed client-IP header from a Next.js proxy.
> - The project was deployed with `railway up` / `vercel deploy` from this machine. To redeploy automatically on `git push`,
>   connect the GitHub repo in each dashboard (Railway: service → Settings → Source; Vercel: Project → Settings → Git).

---

## 0. Before you start

You need:

- A **GitHub** account, plus **Vercel** and **Railway** accounts. Sign in to both with GitHub; it makes connecting the repo easiest.
- **Decide your Vercel project name now**, for example `aeai-preview`. Your site will be `https://aeai-preview.vercel.app`, and you'll give that URL to Railway in step 2.
- **Plans and cost.** Check current pricing. Railway needs a paid or trial plan to run a service plus a database. Vercel's free Hobby plan is for non-commercial use, so a commercial prototype shown to an institution may require Vercel Pro.

## 1. Put the code on GitHub (private repository)

The project has no commits yet. From the project folder:

```bash
cd ~/Desktop/AEAI
git status                    # .env, node_modules, .venv, backend/var must NOT appear
git add .
git commit -m "Al Ramsa prototype"
gh repo create aeai --private --source . --push      # or create a private repo on github.com and push
```

`.gitignore` already excludes `.env`, `backend/var/` (uploads and dev emails), build output, dependencies and test artefacts. A scan of every file that will be committed found no API keys, tokens or personal data. The only passwords in the repo are local-development placeholders (`aeai_dev_password`) and a test-only E2E password. The production API **refuses to start** if it is pointed at that local database.

## 2. Railway: database and API

1. **New Project → Deploy from GitHub repo →** choose `aeai`.
2. Open the new service and go to **Settings**:
   - **Root Directory:** `/backend`
   - **Config-as-code / Railway config file:** `/backend/railway.json`. This sets the Dockerfile build, the pre-deploy step `python -m app.cli predeploy` (migrations plus seed content), and the health check `/api/health`.
   - **Watch paths** (optional): `/backend/**`
   - **Region:** choose one close to your testers. For the UAE, Europe (EU West) or Singapore.
3. **Add the database:** in the project canvas, **+ New → Database → PostgreSQL**.
4. **Add a volume** for uploaded audio: right-click the API service, choose **Attach volume**, and set the mount path to `/app/var`.
5. **Variables** (API service → *Variables* → *Raw editor*). Paste these and replace `aeai-preview` with your Vercel project name:

   ```
   DATABASE_URL=${{Postgres.DATABASE_URL}}
   AEAI_ENV=production
   AEAI_FRONTEND_URL=https://aeai-preview.vercel.app
   AEAI_CORS_ORIGINS=https://aeai-preview.vercel.app
   AEAI_COOKIE_SECURE=true
   AEAI_TRUST_PROXY_HEADERS=true
   AEAI_PREVIEW_UNREVIEWED_CONTENT=true
   AEAI_BILLING_DEV_MODE=true
   AEAI_AI_PROVIDER=none
   AEAI_MAX_AUDIO_UPLOAD_MB=4
   ```

   - `${{Postgres.DATABASE_URL}}` is a Railway reference to the database you added. If you renamed the database service, use that name instead of `Postgres`.
   - Do **not** set `PORT`; Railway provides it.
   - Keep `AEAI_PREVIEW_UNREVIEWED_CONTENT=true`. All bundled lessons are still awaiting native-speaker review, so `false` would hide every lesson.
6. **Networking → Generate Domain.** You get something like `https://aeai-api-production.up.railway.app`. Copy it.
7. Deploy (Railway usually starts automatically). In **Deployments → logs** you should see `Migrations applied.` and `Created: {... 'lesson': 15 ...}`, followed by Uvicorn starting.
8. Check it: open `https://<your-api>.up.railway.app/api/health` in a browser. It should show `{"status":"ok","database":true,...}`. Also, `/api/docs` should return **404** (API docs are off in production).

> If the deploy log shows `Unsafe production configuration: …`, a variable from step 5 is missing or wrong. The message names it.

## 3. Vercel: frontend

1. **Add New → Project →** import the `aeai` repo.
2. **Project Name:** the name you chose (`aeai-preview`).
3. **Root Directory:** `frontend`. The framework (Next.js), install command and build command are detected automatically.
4. **Environment Variables** (Production):

   ```
   AEAI_API_URL=https://<your-api>.up.railway.app
   AEAI_ALLOW_INDEXING=false
   AEAI_PROTOTYPE_NOTICE=true
   ```

   `AEAI_PROTOTYPE_NOTICE=true` shows "Prototype concept prepared for Al Ramsa Institute · not an official Al Ramsa product". Switch it to `false` (and redeploy) only once Al Ramsa approves the app under their name.

   Use no trailing slash, and it must be `https://`; the build stops with a clear error otherwise. These are read **at build time**, so redeploy after changing them.
5. **Deploy.** Your site is `https://aeai-preview.vercel.app`.
6. If Vercel gave you a different URL than you planned, go back to Railway, update `AEAI_FRONTEND_URL` and `AEAI_CORS_ORIGINS`, and redeploy the API.

The prototype tells search engines not to index it (`robots.txt` disallows all, plus an `X-Robots-Tag: noindex` header). Remove that later by setting `AEAI_ALLOW_INDEXING=true`.

## 4. Create your administrator account

Railway CLI:

```bash
npm i -g @railway/cli
railway login
cd ~/Desktop/AEAI && railway link            # choose the project and the API service
railway ssh                                  # opens a shell inside the running API container
python -m app.cli create-admin --email you@yourdomain.com --name "Your Name"   # prompts for a password
exit
```

**Or, without SSH:** copy the database's **`DATABASE_PUBLIC_URL`** from Railway (Postgres → Variables) and run the command from your Mac:

```bash
cd ~/Desktop/AEAI/backend
DATABASE_URL='<DATABASE_PUBLIC_URL>' uv run python -m app.cli create-admin --email you@yourdomain.com
```

Other useful commands (run them the same way):

```bash
python -m app.cli set-role --email reviewer@... --role language_reviewer    # native-speaker reviewers
python -m app.cli set-password --email learner@...                          # reset a tester's password
python -m app.cli content-report                                            # content counts by review status
```

## 5. Smoke test before sharing (≈10 minutes)

On your **phone** and a **laptop**, using the Vercel URL:

- [ ] The landing page loads; Arabic text renders correctly.
- [ ] **Get started**: register, complete onboarding, and reach the dashboard.
- [ ] Start **Greetings**, answer all exercises (get one wrong on purpose), and see the results screen with corrections.
- [ ] **Tutor → Roleplay → Meeting someone new**: reply `وعليكم السلام`, and the scene continues.
- [ ] **Practice → Writing lab**: *Check writing* works.
- [ ] **Profile → Sign out**, then sign in again; your XP and completed lesson are still there.
- [ ] Sign in as admin and open **/admin**: the overview shows your test users.
- [ ] *Forgot password* shows "Email reset isn't available in this preview" (expected unless you configure SMTP; see below).

## 6. What to tell Al Ramsa Institute's testers

Suggested message:

> This is an early prototype of Al Ramsa. Lessons marked **"Awaiting native-speaker review"** were drafted by our team and haven't been checked by native Emirati speakers yet. Your corrections are very welcome. The **Premium** switch on the Plans page is a test feature; no payment is ever taken. Password-reset emails are switched off in this preview, so if you forget your password, contact us. There's no audio recorded by native speakers yet; where your device supports it, a clearly labelled synthetic voice is used instead.

Practical notes:

- Testers create their own accounts. Many sign-ups from one office network are fine (up to 60 per hour per IP address by default).
- If Al Ramsa staff will review language, give them the `language_reviewer` role (step 4) and point them to **/admin/review**.
- Test accounts and their activity are stored in your Railway database. Delete them after the pilot if you promised to (Admin → Users can deactivate; learners can delete their own account from Profile).

## 7. Optional: enable password-reset emails

Add these variables in Railway, using any SMTP provider (many have a free tier):

```
AEAI_EMAIL_BACKEND=smtp
AEAI_SMTP_HOST=smtp.yourprovider.com
AEAI_SMTP_PORT=587
AEAI_SMTP_USERNAME=...
AEAI_SMTP_PASSWORD=...          # keep it only in Railway, never in the repo
AEAI_SMTP_FROM=Al Ramsa <no-reply@yourdomain.com>
```

Reset links use `AEAI_FRONTEND_URL`. The forgot-password page switches back to sending emails automatically.

## 8. Updating, logs, rollback

- **Update:** push to `main`. Vercel and Railway both redeploy. Railway runs migrations before switching traffic.
- **Logs:** Railway → API service → *Deployments → View logs*. Vercel → Project → *Logs*.
- **Roll back:** Vercel → *Deployments → ⋯ → Promote*, and Railway → *Deployments → ⋯ → Redeploy* on a previous build. (Migrations only move forward; this release has a single migration.)
- **Content edits** made in /admin live in the database and are kept across deploys. The seed step never overwrites them.

## 9. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Vercel build fails: "AEAI_API_URL is not set" or "must be an https:// URL" | Set it in Vercel → Settings → Environment Variables, then redeploy. |
| Site loads but every action says "Can't reach Al Ramsa" or shows 502/504 | `AEAI_API_URL` is wrong, or the Railway service is down. Open `<api>/api/health`. |
| Railway deploy fails with `Unsafe production configuration` | Fix the variable the message names (step 2.5). |
| Sign-in "works" but you're immediately signed out | You're on the Railway URL instead of the Vercel URL, or `AEAI_COOKIE_SECURE` isn't `true`. Always use the Vercel link. |
| Everyone suddenly gets "Too many attempts" | `AEAI_TRUST_PROXY_HEADERS` isn't `true`, so all users share Vercel's IP. Set it and redeploy. |
| No lessons visible | `AEAI_PREVIEW_UNREVIEWED_CONTENT` is `false` while content is still awaiting review. |
| Uploaded audio disappears after a deploy | No volume is mounted at `/app/var` (step 2.4). |
| Audio upload fails for large files | Keep files under 4 MB (`AEAI_MAX_AUDIO_UPLOAD_MB`). Requests pass through Vercel's proxy, which limits body size. |

## 10. What was verified locally, and what wasn't

**Verified locally, in a production rehearsal.** I used a separate database with a random password, `AEAI_ENV=production`, Secure cookies, proxy trust, `PORT` from the environment, the exact `railway.json` pre-deploy command, and a Next.js production build proxying to the API.

- Migrations and seed ran, and running them twice is harmless.
- `/api/health` is OK, and `/api/docs` is disabled.
- Cookies come back `HttpOnly; Secure; SameSite=Lax` through the proxy.
- `robots.txt` and the noindex headers are served.
- Unsafe production settings are refused at startup.
- The full browser journey passed on **desktop and on a Pixel 7 phone viewport**: register → onboarding → dashboard → lesson → mistake and corrections → writing lab → tutor roleplay → saved progress → sign out → sign in → progress kept. Responsive checks passed too (no horizontal scrolling; bottom navigation on mobile).
- Backend: 79 tests, ruff and mypy all pass. Frontend: type check, lint and 13 unit tests pass.

**Not verified, because nothing has been deployed yet:**

- The Docker image hasn't been built on this machine (the Docker daemon wasn't running). Railway will build `backend/Dockerfile` itself; check the first build log.
- That Vercel's proxy forwards the visitor's IP in `X-Forwarded-For`. This is expected; if rate limits look shared after launch, see the troubleshooting table.
- The exact names of Railway and Vercel settings can change; the concepts above stay the same.
