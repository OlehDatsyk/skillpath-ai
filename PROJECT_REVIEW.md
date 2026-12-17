# SkillPath AI — project review

Review of version 1.0.0 (2026-12-16): functional, AI, privacy and security audit, what was fixed, and what
remains a known limitation. Every claim below was checked against the code or a run; nothing is marked verified
that was not actually exercised.

## 1. How it was checked

| Check | Result |
|---|---|
| Backend tests (`pytest`, real PostgreSQL, every AI provider mocked) | 103 passed |
| Frontend tests (`vitest`) | 21 passed |
| `ruff check`, `ruff format --check`, `mypy app` | clean |
| `bandit -r app -ll` | no medium/high findings |
| `pip-audit`, `npm audit --omit=dev` | no known vulnerabilities |
| Alembic upgrade → downgrade → upgrade → `alembic check` | no drift |
| `tsc`, `eslint`, `vite build` | clean |
| Docker image build + `docker compose up --wait` | healthy (image 388 MB) |
| `backend/scripts/smoke_test.py` against the Docker stack | 24/24 checks passed |
| Manual walkthrough in a browser (local server, AI off) | see §2 |

**Not verified:** real calls to Anthropic, OpenAI or Gemini (no paid requests were made; the provider adapters,
schema validation, guard and fallbacks are covered by mocked tests only).

**Live deployment (2026-12-17):** https://skillpath-ai-br3e.onrender.com via `render-shared-db.yaml` (free plan,
shared database, schema `skillpath`, AI not configured). `/api/health/ready` reported database, migration 0001 and
the catalogue (30 skills, 8 roles) OK; the smoke test passed 24/24 against it; security headers (CSP, HSTS,
frame and content-type options) were present and API docs were disabled.

## 2. Functional walkthrough

Done in a browser against a fresh database with a fictional account: register → onboarding (5 steps) → gap
analysis → build roadmap (99 tasks, honest "does not fit your date" note at 5 h/week) → complete a task →
reorder → pause/resume → regenerate a phase → tutor explanation (built-in) → bank quiz (score + explanations) →
portfolio project with a GitHub link ("Not verified") → evidence upload → rule-based summary → analytics →
settings (AI status, export, delete-account dialog).

## 3. Findings and fixes

| # | Area | Finding | Fix |
|---|---|---|---|
| 1 | Functional | A new account landed on the dashboard instead of the onboarding after sign-up. | Guest-only routes send accounts with unfinished onboarding to `/onboarding`. |
| 2 | Functional | Regenerating a phase with an unchanged skill profile archived every unstarted task and re-added identical copies (churn, lost custom ordering, a misleading "archived 31" message). | Unstarted generated tasks the new plan would recreate unchanged are now kept as they are (`kept_unchanged`); test updated. |
| 3 | AI | When AI quiz generation fell back to the question bank, the quiz was labelled "builtin" instead of "bank". | Fallback labels the source correctly. |
| 4 | Privacy copy | The remove-skill dialog said evidence would be deleted; the backend keeps history and evidence. | Copy now matches the behaviour. |
| 5 | Privacy copy | Settings described the data sent to AI inaccurately (mentioned the name; omitted portfolio text for AI summaries). | Copy now matches exactly what the prompts contain. |
| 6 | Functional | The skill-level chart read numeric keys while the API returns level labels, so it showed nothing. | Chart iterates the level labels. |
| 7 | Data viz | The dashed weekly-goal line disappeared when the goal was above every bar. | The axis extends to include the goal. |
| 8 | Accessibility | Active onboarding step and selected level buttons used white text on the light accent colour in dark mode (low contrast). | Use the primary/primary-foreground pair, which meets contrast in both themes. |
| 9 | Layout | The tutor's four tabs overflowed their card at common widths. | Tabs wrap into a 2×2 / 1×4 grid. |
| 10 | Layout | Roadmap phases showed "Phase 1" twice (eyebrow and title); a stray separator preceded the dates. | Removed the duplicates. |
| 11 | Tests | Test helpers dropped extra headers and a refresh-reuse test sent two cookies, hiding real behaviour. | Helpers merge headers; the test clears the cookie jar first. Both behaviours are now genuinely tested. |
| 12 | Frontend | React key warning in the gap table. | Keyed fragments. |

## 4. AI review

- Optional and off by default without a key; every AI entry point reports "not configured" clearly and falls
  back to built-in content (verified in the UI and in tests).
- Called only on an explicit learner action; daily per-user quota.
- Minimal prompts: no email, password, name or files. Learner text is fenced as data.
- Output: Pydantic schemas; links outside an allowlist removed (models invent course URLs); promises of jobs,
  interviews or salaries removed; confidence and uncertainty notes always shown.
- AI cannot overwrite progress: roadmap AI only drafts task wording inside the same rules as the rule-based
  planner (completed/in-progress/edited tasks are kept).
- Portfolio and gap screens never present AI or self-reported data as verified.

## 5. Privacy review

- No public profiles; every learner record is owner-scoped (cross-account access returns 404 — covered by tests
  and by the smoke test).
- Full JSON export and hard account deletion (password required).
- Evidence files stored in the database, downloadable only by their owner, as attachments.
- Logs contain no learning content; a redaction filter removes credentials.
- Test data is fictional (`example.com` addresses, invented learners).

## 6. Security review

See [SECURITY.md](SECURITY.md) for the full model. Highlights: Argon2id, in-memory access token + rotating
httpOnly refresh cookie with reuse detection, CSRF header + SameSite=Strict, lockout and rate limits, strict CSP
and security headers, upload sniffing, validated links, non-root container, no secrets in the repository
(`render.yaml` only uses Render-generated or dashboard-entered values; CI asserts this).

## 7. Known limitations (accepted)

1. Skill levels and evidence are self-reported and never verified; the UI says so wherever it matters.
2. The catalogue is curated reference data, not labour-market data; hour estimates are rough.
3. Rate limits and lockout are in memory (single process); they reset on restart.
4. Registration reveals whether an email is registered (rate-limited).
5. Evidence files are not malware-scanned (only served back to their owner as attachments).
6. The shared-database Blueprint is for demos with test accounts only.
7. Real AI provider behaviour has only been tested with mocks.
