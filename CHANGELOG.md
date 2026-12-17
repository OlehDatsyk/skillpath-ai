# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [1.0.0] — 2026-12-16

First public release.

### Added
- Accounts with Argon2id passwords, rotating refresh cookies, lockout and rate limits; learner/admin roles.
- Five-step onboarding: experience, goal and target role, time, learning formats, first skill ratings.
- Skill profile with 30 curated skills in 9 categories, private custom skills, confidence, history and evidence.
- Career explorer with 8 curated reference roles, role comparison and private custom roles.
- Explainable gap analysis (demonstrated / self-reported / needs improvement / missing, readiness, priorities,
  hour estimates) with the method shown in the app.
- Roadmaps: phased plans scheduled around weekly hours; edit, add, reorder, complete, skip, pause/resume, target
  date, partial regeneration that keeps progress, archive/restore, history, feasibility notes, weekly view.
- Learning assistant: explanations, exercises and answer reviews; built-in content without AI.
- Quizzes: curated question bank, AI or learner-written quizzes, checkpoints, explanations, flagging, history.
- Portfolio: projects, skills, links ("not verified"), private evidence files, rule-based or AI summary.
- Progress analytics with table views; study-session log; dashboard.
- Settings: preferences, password change, AI status and data disclosure, JSON export, account deletion.
- Optional AI via Anthropic, OpenAI or Gemini with schema validation, link allowlist, promise filter and quotas.
- Docker image, Docker Compose, Start App scripts for Windows and macOS, Render Blueprints (own or shared free
  database), GitHub Actions CI with a Docker smoke test.

### Deployed
- Live on Render (free tier, shared database): https://skillpath-ai-br3e.onrender.com — verified with the smoke test.

### Fixed (during the pre-release audit — see PROJECT_REVIEW.md)
- New accounts are sent to the onboarding.
- Regenerating unchanged phases no longer archives and re-adds identical tasks.
- Quiz fallback source label, skill-level chart, weekly goal line, dark-mode contrast, tutor tab overflow and
  copy that did not match the privacy behaviour.
