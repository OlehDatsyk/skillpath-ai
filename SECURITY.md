# Security

## Reporting a vulnerability

Please report security issues privately through GitHub's **Security → Report a vulnerability** on this
repository (private vulnerability reporting). Do not open a public issue for a vulnerability, and do not include
real personal data in a report. You should get a first answer within a week.

## Supported versions

Only the latest `main` is supported.

## Security model

### Accounts and sessions
- Passwords: Argon2id (argon2-cffi defaults), 10–200 characters, at least three character classes; transparent
  re-hashing when parameters change.
- Short-lived JWT access token (15 min) kept **in memory** in the browser (never in localStorage).
- Refresh token in an `httpOnly`, `SameSite=Strict`, `Secure` (in production) cookie scoped to `/api/auth`,
  rotated on every use; reuse of an old refresh token revokes the whole token family.
- Changing the password or the role bumps a token version, which invalidates every existing session; deleting
  the account removes its sessions with it.
- Login lockout after repeated failures, plus rate limits on registration, login (per IP and per email), refresh,
  password change, account deletion, AI calls and uploads.
- CSRF: cookie endpoints require a custom `X-SP-Client` header, which a browser sends cross-site only after a
  CORS preflight that is allowed for the configured frontend origin alone; together with `SameSite=Strict` this
  blocks cross-site requests.

### Authorisation and privacy
- Roles: `learner` (default) and `admin` (can curate the shared catalogue; granted only from the server CLI:
  `python -m app.cli make-admin EMAIL`).
- Every learner record carries `user_id`; every query is scoped to the current user and other users' records
  return **404** (no existence leak). Custom skills and roles are private to their creator.
- There are **no public profiles** and no sharing features: learning profiles, progress, quiz results, tutor
  history and portfolio files are visible only to their owner.
- Data export (`/api/account/export`) returns everything stored about the learner as JSON; account deletion
  (password required, plus typing `DELETE` in the UI) removes every row and file of the account.

### Input and uploads
- All request bodies are validated with Pydantic (types, lengths, ranges); JSON bodies are size-limited.
- Evidence files: allowlisted extensions (PNG, JPEG, WebP, PDF, TXT, MD), content sniffed by magic bytes and
  required to match the extension, size and per-user/global storage limits, safe file names. Files are stored in
  PostgreSQL (not on disk) and only downloaded as attachments with `X-Content-Type-Options: nosniff`.
- Links supplied by learners are validated (`http`/`https` only) and rendered with `rel="noopener noreferrer"`.
  GitHub links are checked for format only and are always labelled "not verified".

### AI
- AI is optional and off without a key. It is called only when the learner explicitly picks an AI option.
- Prompts contain only what the request needs — never email, password, name or uploaded files. Learner text is
  fenced as data in the prompt (prompt-injection mitigation).
- Outputs are validated against schemas; links outside an allowlist of documentation sites, and promises of jobs,
  interviews or salaries, are removed; invalid output falls back to built-in content.
- Per-user daily AI quota. API keys live only in environment variables and are never returned by the API.

### Transport, headers and logging
- Security headers on every response: Content-Security-Policy (no inline scripts), HSTS (production),
  `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`;
  `Cache-Control: no-store` on API responses.
- API docs (`/api/docs`) are disabled in production.
- Logs never contain learning content, answers or profile text; a redaction filter scrubs tokens, API keys,
  passwords and connection strings from any log record as a last line of defence.
- Production refuses to start with the development JWT secret or one shorter than 32 characters.

### Supply chain and CI
- CI runs ruff, mypy, bandit, pytest (103 tests, AI mocked), Alembic drift checks, `pip-audit`, `npm audit`,
  Blueprint validation and a Docker smoke test, with read-only permissions and no secrets.
- The Docker image runs as an unprivileged user and contains only runtime dependencies.

## Known limitations

- Rate limits and lockout counters are in memory: they reset on restart and are per process.
- Registration reveals whether an email is already registered (rate-limited to 5 attempts per hour per IP).
- Evidence files are not scanned for malware; they are only ever served back to their owner, as attachments.
- `render-shared-db.yaml` shares one database between demo apps; use `render.yaml` or a paid database for real
  learners.
