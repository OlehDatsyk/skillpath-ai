# SkillPath AI — instructions

1. [Run it on your computer](#1-run-it-on-your-computer)
2. [Use the app](#2-use-the-app)
3. [Configuration](#3-configuration)
4. [Turn on AI (optional)](#4-turn-on-ai-optional)
5. [Deploy to Render (free)](#5-deploy-to-render-free)
6. [Maintenance](#6-maintenance)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Run it on your computer

### The easy way (Docker)

1. Install and start [Docker Desktop](https://www.docker.com/products/docker-desktop/).
2. Double-click **`Start App.bat`** (Windows) or **`Start App (Mac).command`** (macOS; the first time: right-click
   → Open).
3. Wait for "SkillPath AI is running at http://localhost:8103" — the browser opens by itself. The first build
   takes a few minutes.

The script writes a `.env` file with random secrets the first time. Keep it: it holds the database password.

Stop: `docker compose down` (your data is kept). Delete everything: `docker compose down -v`.
Use another port: set `SP_PORT=8200` in `.env`.

### For development

See [README → Development setup](README.md#development-setup): PostgreSQL on port 5469, backend on :8000,
frontend on :5173 with hot reload.

## 2. Use the app

1. **Create an account** (email + password of at least 10 characters using three of: lowercase, uppercase,
   digits, symbols). No email is sent; there is no verification step.
2. **Onboarding** (about two minutes, can be skipped and redone from Settings):
   experience → goal and target role → weekly hours, timeframe and study days → how you like to learn → rate the
   skills of your target role. You land on the gap analysis.
3. **Skill profile** — add or update skills (0 None … 4 Expert) and your confidence. Add evidence links (a
   course certificate, a blog post, a repository). Every change is kept in the history; removing a skill keeps
   its history and evidence.
4. **Career explorer** — read the reference roles, compare up to five, set one as your target, or create a
   private custom role.
5. **Gap analysis** — see each requirement's status and why, your core readiness, what to learn first and rough
   hour estimates. The method is shown at the bottom of the page.
6. **Roadmaps** — *Build roadmap* creates a plan from your current gaps and weekly hours.
   - Tick tasks off (the time is logged to your study time), mark them in progress or skipped, edit them, add your
     own, move them up/down or to another phase.
   - **Pause** freezes the due dates; **Resume** shifts open tasks by the paused time.
   - **Target date** moves the deadline (optionally adjusting weekly hours).
   - **Regenerate** rebuilds chosen phases from your *current* skill profile. Completed, in-progress and skipped
     tasks are always kept; tasks you added or edited are kept unless you tick "Also replace…"; replaced tasks go
     to the **Archived** tab, from where they can be restored.
   - **History** lists every change. A planning note tells you honestly when the plan does not fit your date.
7. **AI tutor** — ask for an explanation, a practice exercise, or a review of your answer. Without AI you get
   clearly labelled built-in content. Past questions are under *History* and can be deleted.
8. **Quiz centre** — create a quiz for any skill (from the question bank, by AI if configured, or write your
   own), take it, read the explanations, flag a wrong question (it stops counting), retake.
9. **Portfolio** — add projects, link skills, attach evidence files (PNG, JPEG, WebP, PDF, TXT, MD up to 2 MB),
   and generate a summary you can copy. Repository links are shown as "not verified".
10. **Progress** — weekly study time against your goal, quiz scores, skill levels, streaks; log extra study time.
    Every chart has a *Table* button.
11. **Settings** — profile and learning preferences, password, AI status and what is sent, **Export all my data**,
    **Delete my account**.

## 3. Configuration

All settings are environment variables (see [.env.example](.env.example) for the full list with comments).

| Variable | Default | Meaning |
|---|---|---|
| `APP_ENV` | `development` | `production` enables secure cookies, HSTS, hides API docs and requires a strong `JWT_SECRET_KEY` |
| `JWT_SECRET_KEY` | dev value | ≥ 32 random characters in production |
| `DATABASE_URL` | local :5469 | PostgreSQL URL (`postgres://` URLs are accepted) |
| `DB_SCHEMA` | empty | put all tables in this schema (to share a database) |
| `REGISTRATION_ENABLED` | `true` | allow new accounts |
| `MAX_UPLOAD_BYTES` | 2 MB | per evidence file |
| `MAX_FILES_PER_USER` / `MAX_STORAGE_BYTES_PER_USER` | 30 / 20 MB | per learner |
| `MAX_TOTAL_STORAGE_BYTES` | 0 (no cap) | all evidence files on the server |
| `AI_PROVIDER` | `auto` | `auto`, `none`, `anthropic`, `openai`, `gemini` |
| `AI_REQUESTS_PER_DAY_PER_USER` | 40 | AI cost cap |
| `FRONTEND_DIST` | empty | serve the built web UI from the API (set in Docker) |

Generate a secret: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

## 4. Turn on AI (optional)

AI calls are billed by the provider. To enable:

1. Create an API key with Anthropic, OpenAI or Google AI Studio.
2. Put **one** of `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` in `.env` (local) or in the Render
   service's *Environment* page (never in a file in the repository).
3. Restart. Settings → *Privacy & AI* shows the provider and model.

To switch AI off again, remove the key or set `AI_PROVIDER=none`. The app keeps working with built-in content.

## 5. Deploy to Render (free)

1. Push the repository to GitHub (already public at https://github.com/OlehDatsyk/skillpath-ai).
2. Render dashboard → **New → Blueprint** → connect the repository.
3. Choose the Blueprint file:
   - `render.yaml` creates the web service **and** a free PostgreSQL;
   - `render-shared-db.yaml` uses an existing free database (edit `fromDatabase.name` if yours is not called
     `apiatlas-db`), with tables in the `skillpath` schema. Use this when your one free database is taken.
4. Click **Apply**. Render builds the Docker image (about 5–8 minutes), runs the migrations and starts the app.
   `JWT_SECRET_KEY` is generated by Render and the database URL is filled in by Render — you type no secrets.
5. Open the service URL, check `/api/health/ready`, create an account.
6. Optional: run the end-to-end check from your computer:
   `python backend/scripts/smoke_test.py https://<your-service>.onrender.com` (creates and deletes two test
   accounts).

Free-tier notes: the service sleeps after 15 minutes without traffic (the next request takes about a minute);
free databases expire after 30 days; 512 MB RAM. Pushes to `main` redeploy automatically.

## 6. Maintenance

- **Catalogue:** curated skills, roles and quiz questions live in `backend/app/catalog/` and are applied at every
  start (idempotent). An admin (`python -m app.cli make-admin EMAIL`) can also edit shared roles in the app.
- **Migrations:** after changing models, `alembic revision --autogenerate -m "..."`, review, then
  `alembic upgrade head`. CI fails if models and migrations drift.
- **Backups:** `docker compose exec db pg_dump -U skillpath skillpath > backup.sql` (keep backups private — they
  contain learner data).
- **Dependencies:** CI runs `pip-audit` and `npm audit` on every push.

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| "Docker is installed but not running" | Start Docker Desktop and wait until it says *running*. |
| Port 8103 already in use | Set `SP_PORT` to a free port in `.env`, run the start script again. |
| "Too many requests" on sign-up | Registration is limited to 5 per hour per IP address; wait, or restart the local app. |
| AI options say "not configured" | No key set, or `AI_PROVIDER=none`. See section 4. |
| Render: first request is slow | Free services sleep when idle; wait about a minute. |
| Render: "could not connect to server" | The free database may have expired (30 days); create a new one and redeploy. |
| `docker compose logs app` shows migration errors | Make sure `DATABASE_URL` points to an empty or SkillPath database / schema. |
