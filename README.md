# SkillPath AI

Career goals, skill profiles, **explainable skill-gap analysis** and **personalised learning roadmaps** — with
quizzes, a learning assistant, a project portfolio and progress analytics. Everything works **without any AI
key**; AI (Anthropic, OpenAI or Gemini) is optional and only drafts content that the learner stays in control of.

> SkillPath is a planning and study aid. It does not verify skills, does not promise jobs, interviews, salaries or
> career outcomes, and its learning plans are suggestions, not guarantees.

**Live demo:** https://skillpath-ai-br3e.onrender.com — free Render tier (sleeps when idle; the first request can take
about a minute). Verified 2026-12-17: readiness check plus all 24 end-to-end smoke checks passed. It is a demo on a
shared free database: use a test account and fictional data only.
**Repository:** https://github.com/OlehDatsyk/skillpath-ai

---

## What it does

| Area | What the learner gets |
|---|---|
| **Onboarding** | Five short steps: experience, goal and target role, weekly time and study days, preferred learning formats and tutor level, first skill ratings. Can be skipped and redone later. |
| **Skill profile** | 30 curated skills in 9 categories (plus private custom skills), rated 0–4 (None → Expert) with a confidence score. Every change is kept in the skill history; evidence links can be attached. |
| **Career explorer** | 8 curated reference roles (Frontend, Backend, Full-Stack, Data Analyst, Data Scientist, DevOps/Cloud, QA Automation, Application Security). Compare up to 5 roles side by side, or create private custom roles. Role profiles are reference information, not job descriptions. |
| **Gap analysis** | Per-requirement status — *demonstrated*, *self-reported*, *needs improvement*, *missing* — with core readiness, evidence coverage, priorities and hour estimates. The formula is shown in the app and can be checked by hand. |
| **Roadmaps** | Phases of related skills with topics, practice, mini-projects, revision and checkpoints, scheduled around the learner's weekly hours. Edit, add, reorder, complete, skip, pause/resume, change the target date, regenerate selected phases. Completed work is never deleted silently: removed tasks are archived and restorable, and every change is in the history. A feasibility check says honestly when a plan does not fit the target date. |
| **Learning assistant** | Explanations, practice exercises and answer reviews at the learner's level. Without AI it shows clearly labelled built-in study outlines and rubric-based reviews. AI answers carry a confidence note; links outside an allowlist and any job/salary promises are removed. |
| **Quizzes** | Single/multiple choice, short answer and practical questions from a curated bank (or AI-drafted / learner-written), checkpoints linked to roadmap tasks, explanations, flagging of wrong questions, score history. |
| **Portfolio** | Projects with skills, outcomes, repository and demo links and private evidence files (PNG, JPEG, WebP, PDF, TXT, MD). Repository links are checked for format only and are **always shown as "not verified"** — SkillPath does not connect to GitHub. A rule-based (or AI) summary can be copied for a CV. |
| **Progress** | Weekly study time against the weekly goal, quiz scores, skill-level distribution, streaks and consistency, study-session log. Every chart has a table view. |
| **Settings** | Profile and preferences, password change, AI status (which provider, what data is sent), full JSON data export, account deletion. |

Learning profiles and progress are **private**: there are no public profiles, and every record is scoped to its
owner (another account gets a 404).

## Quick start (Docker, recommended)

Requirements: [Docker Desktop](https://www.docker.com/products/docker-desktop/).

- **Windows:** double-click `Start App.bat`
- **macOS:** double-click `Start App (Mac).command` (first time: right-click → Open)

The script creates a `.env` with random secrets, builds the image, starts PostgreSQL and the app, waits until it
is ready and opens **http://localhost:8103**. Create an account and follow the onboarding.

Manually:

```bash
cp .env.example .env              # then set JWT_SECRET_KEY and POSTGRES_PASSWORD to random values
docker compose up -d --build      # http://localhost:8103
docker compose down               # stop (data is kept); add -v to delete the database
```

## Development setup

Requirements: Python 3.12+, Node 22+, PostgreSQL 15+ (or Docker for the database).

```bash
# Database (port 5469 to stay clear of other local projects)
docker run -d --name skillpath-db -e POSTGRES_USER=skillpath -e POSTGRES_PASSWORD=skillpath \
  -e POSTGRES_DB=skillpath -p 127.0.0.1:5469:5432 postgres:17-alpine

# Backend - http://localhost:8000 (API docs at /api/docs when APP_ENV is not production)
cd backend
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:create_app --factory --reload

# Frontend - http://localhost:5173 (proxies /api to :8000)
cd frontend
npm ci
npm run dev
```

The curated catalogue (skills, roles, question bank) is loaded automatically at startup and can be re-applied
with `python -m app.cli seed`. To let an account curate the shared catalogue: `python -m app.cli make-admin EMAIL`.

## AI providers (optional)

Set **one** key in `.env` (or in Render's environment) and keep `AI_PROVIDER=auto`:

| Provider | Variable | Default model |
|---|---|---|
| Anthropic | `ANTHROPIC_API_KEY` | `claude-opus-5-5` (`ANTHROPIC_MODEL`) |
| OpenAI | `OPENAI_API_KEY` | `gpt-4.1-mini` (`OPENAI_MODEL`) |
| Google Gemini | `GEMINI_API_KEY` | `gemini-2.5-flash` (`GEMINI_MODEL`) |

Without a key — or with `AI_PROVIDER=none` — the app says so in Settings and next to every AI option, and uses
built-in content instead. AI is only called when the learner explicitly picks an AI option. It receives the text
needed for that request (the question or answer, skill and level; for roadmaps the skill names, gaps and weekly
hours; for an AI portfolio summary the project titles, skills and descriptions) — **never** the email, password,
name or uploaded files. Every AI output is validated against a schema; invalid output falls back to built-in
content. A per-user daily limit (`AI_REQUESTS_PER_DAY_PER_USER`) caps cost. Provider calls are billed by the
provider.

The automated tests mock every provider; no test or CI job makes a paid AI request.

## Tests and checks

```bash
cd backend && pytest -q          # 103 tests, real PostgreSQL (TEST_DATABASE_URL), AI mocked
ruff check . && ruff format --check . && mypy app && bandit -r app -ll -q
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
python backend/scripts/smoke_test.py http://localhost:8103   # 24 end-to-end checks against a running server
```

GitHub Actions runs all of the above plus `alembic` upgrade/downgrade/drift checks, `pip-audit`, `npm audit`,
Blueprint/Compose validation, and a Docker build followed by the smoke test.

## Deployment (Render)

Two free-tier Blueprints are included:

- **`render.yaml`** — web service + its own free PostgreSQL.
- **`render-shared-db.yaml`** — web service only, using an existing free PostgreSQL in its own schema
  (`DB_SCHEMA=skillpath`). Render allows one active free database per workspace.

Render → **New → Blueprint** → select this repository (and the Blueprint path) → **Apply**. `JWT_SECRET_KEY` is
generated by Render; the database URL is filled in by Render; AI keys are optional and entered only in Render's
dashboard. Free web services sleep after 15 minutes idle (the first request then takes about a minute) and free
databases expire after 30 days. Step-by-step instructions are in [INSTRUCTION.md](INSTRUCTION.md).

## Project structure

```
backend/
  app/
    main.py            app factory, security headers, SPA serving
    config.py          settings (environment variables)
    models.py          SQLAlchemy models (every learner row carries user_id)
    catalog/           curated skills, roles and question bank + idempotent seeding
    services/          gap analysis, roadmap generation/scheduling, quizzes, uploads, analytics
    ai/                providers, prompts, output schemas, guard (links/promises/injection), fallbacks
    routers/           auth, profile, catalogue, skills, roadmaps, quizzes, tutor, projects, progress, account
  alembic/             migrations
  tests/               pytest suite (PostgreSQL, AI mocked)
  scripts/smoke_test.py
frontend/
  src/pages/           one page per area
  src/components/      app shell, shared UI, Radix-based primitives
  src/lib/             API client (in-memory access token), auth, hooks, types
docker/start.sh        migrations + uvicorn
Dockerfile             frontend build + Python runtime, non-root
render.yaml, render-shared-db.yaml, docker-compose.yml
```

## Documentation

- [INSTRUCTION.md](INSTRUCTION.md) — install, use, configure, deploy, troubleshoot
- [SECURITY.md](SECURITY.md) — security model and how to report issues
- [PROJECT_REVIEW.md](PROJECT_REVIEW.md) — audit findings, fixes and known limitations
- [CHANGELOG.md](CHANGELOG.md)

## Limitations

- Skill levels and evidence are self-reported; SkillPath does not verify them or any repository.
- The catalogue is a curated reference, not labour-market data; hour estimates are rough planning figures.
- AI output can be wrong; it is labelled, validated and filtered, but should be checked.
- Rate limits are in memory (one process); a multi-instance deployment needs a shared store.

## License

[MIT](LICENSE)
