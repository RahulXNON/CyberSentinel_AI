# OWASP Top 10 (2021) — learned through this codebase

This document maps every OWASP Top 10 category to **real code in this
repository**. Each section shows the vulnerable pattern, the secure pattern we
actually shipped, and where to read it. It grows with every feature we build.

Legend: ✅ implemented here · 🔜 planned · 📖 concept only (no surface yet)

---

## A01:2021 — Broken Access Control ✅

The #1 risk. It means users can act outside their intended permissions —
usually because the server trusts identifiers the client sends.

### Vulnerable pattern (IDOR — Insecure Direct Object Reference)

```python
@router.get("/projects/{project_id}")
async def get_project(project_id: UUID, session: AsyncSession):
    # BUG: any authenticated user can read ANY project by guessing its id.
    return await session.get(ProjectModel, project_id)
```

### What we shipped instead

Authorization is derived from a **verified membership row**, never from the
URL. Then the query filters by tenant *before* the record id:

```python
# application/projects/service.py
await self._organizations.require_membership(user_id, organization_id)

# infrastructure/db/repositories/projects.py — org filter comes first
select(ProjectModel).where(
    ProjectModel.organization_id == organization_id,
    ProjectModel.id == project_id,
)
```

Even if an attacker steals a valid project UUID, it is useless outside its own
organization — the query simply returns nothing (test:
`test_projects_never_leak_across_tenants`).

Two more access-control decisions worth studying:

- **404, not 403, for non-members** (`NotFoundError` in
  `application/organizations/service.py`). A 403 confirms the resource exists;
  a 404 makes "no access" and "doesn't exist" indistinguishable, killing
  tenant enumeration.
- **Role checks are server-side only** (`require_write_membership`,
  `WRITE_ROLES`). The UI hides buttons for read-only members, but that is
  cosmetic — the service layer re-checks on every request. Hiding a button is
  never access control.
- **Vertical privilege rules**: only owners mint admins; the owner can never
  be removed (`add_member` / `remove_member`). Tests:
  `tests/unit/test_members.py`.

## A02:2021 — Cryptographic Failures ✅

Formerly "Sensitive Data Exposure": weak or missing crypto for data at rest
and in transit.

### Vulnerable patterns

```python
password_hash = hashlib.md5(password.encode()).hexdigest()   # crackable in seconds
token = jwt.encode(claims, "secret")                          # guessable key
user.password  # storing or returning the plaintext at all
```

### What we shipped instead

- **Argon2id** password hashing via `pwdlib` — the current OWASP-recommended
  algorithm (memory-hard, GPU-resistant). See
  `application/identity/security.py::hash_password`.
- **JWT secrets are enforced**: ≥32 chars, required in production, held in a
  pydantic `SecretStr` so it can't leak via repr/logs
  (`settings.py::require_strong_jwt_secret`).
- Access tokens are **short-lived (1h)** and carry a `type: access` claim so
  future refresh tokens can't be replayed as access tokens.
- Responses never contain credential material — `UserResponse` whitelists
  fields; there is no code path that serializes `password_hash`
  (test: `test_register_returns_public_account`).

## A03:2021 — Injection ✅

Untrusted data changing the meaning of a query or command.

### Vulnerable pattern

```python
await session.execute(text(f"SELECT * FROM users WHERE email = '{email}'"))
# email = "x' OR '1'='1" → returns every user
```

### What we shipped instead

Every query in `infrastructure/db/repositories/` goes through SQLAlchemy's
expression language, which parameterizes values — user input is data, never
SQL:

```python
select(UserModel).where(UserModel.email == email)   # bound parameter, not string
```

Defense in depth: pydantic schemas (`presentation/api/v1/schemas.py`) validate
types, lengths, and formats *before* any value reaches a service. Ruff's `S`
(bandit) rules run in CI and flag `text()` misuse or `eval`-style sinks.

## A04:2021 — Insecure Design ✅

Flaws in the design itself — no amount of correct implementation fixes a
missing control.

Design decisions in this codebase to study:

- **Opaque authentication failures.** Login returns the same 401 body for
  "email not found" and "wrong password" (`errors.py::authentication_error_handler`),
  and `verify_password` runs Argon2 against a dummy hash when the user doesn't
  exist (`security.py::_DUMMY_HASH`) so response *timing* doesn't reveal
  account existence either. Attack prevented: account enumeration.
- **Tenant boundary as an invariant, not a feature.** Every product table
  carries `organization_id` from day one (see `docs/architecture.md`); it is
  not bolted on later.
- **Fail closed.** If the database is missing the readiness check returns 503;
  if `JWT_SECRET_KEY` is unset in production the app refuses to boot at all.
- **Password policy at the contract**: minimum 12 characters enforced in the
  schema, so no handler can forget it.

## A05:2021 — Security Misconfiguration ✅

Insecure defaults, verbose errors, unnecessary features left enabled.

What we shipped:

- **Errors never leak internals.** Every failure is normalized to RFC 9457
  problem+json (`errors.py`); stack traces go to logs, clients get
  `"An unexpected error occurred."`. Even 422 validation errors hide pydantic's
  internal structure.
- **Secrets fail loudly, not silently.** Compose refuses to start without
  `POSTGRES_PASSWORD` / `JWT_SECRET_KEY` (`${VAR:?}` syntax in
  `docker-compose.yml`) instead of booting with an empty password.
- **Containers run as non-root** (`docker/api.Dockerfile` creates the `app`
  user) with a slim runtime image containing no build tools.
- `.env` is gitignored; only `.env.example` with placeholders is committed.
- ReDoc disabled; a single documented docs endpoint (`main.py`).

## A06:2021 — Vulnerable and Outdated Components ✅

You are as secure as your worst dependency.

What we shipped:

- **Locked dependency graph** — `uv.lock` pins every transitive dependency;
  the Docker build uses `uv sync --frozen` so images are reproducible.
- Version **floors and ceilings** in `pyproject.toml` (e.g.
  `pyjwt>=2.10,<3.0`) — old vulnerable releases can't resolve.
- We chose **maintained** libraries deliberately: `pwdlib` over the abandoned
  `passlib`, `PyJWT` over `python-jose` (history of CVEs).
- 🔜 Add dependency scanning (`pip-audit` or Dependabot) to CI.

## A07:2021 — Identification and Authentication Failures ✅

Weak login, session, or credential handling.

What we shipped (see `application/identity/` and `tests/unit/test_auth.py`):

- Argon2id hashing + timing-equalized verification (also A02/A04).
- **12-character minimum** passwords — length beats complexity rules
  (NIST 800-63B).
- Stateless **JWT access tokens with 1-hour expiry**; `exp`/`iat`/`sub` are
  *required* claims at decode time — a token without an expiry is rejected
  (`security.py::decode_subject`).
- Bearer tokens validated by signature; inactive accounts are rejected even
  with a valid token (`AuthService.get_active_user`).
- `WWW-Authenticate: Bearer` on every 401, per RFC 6750.
- 🔜 Refresh tokens, rate limiting on login, MFA.

## A08:2021 — Software and Data Integrity Failures ✅ / 🔜

Trusting code or data without verifying integrity.

- **CI as an integrity gate**: `.github/workflows/quality.yml` runs lint,
  strict typing, and tests on every PR — unreviewed code doesn't merge.
- **Migrations are code-reviewed files** (`backend/alembic/versions/`), applied
  in order — schema changes are auditable, never ad-hoc SQL against prod.
- JWTs are signed (HS256) — clients cannot alter `sub` without invalidating
  the signature. Try it: edit one character of a token and `/auth/me` → 401.
- 🔜 When scanners run user-supplied code, workers execute in isolated
  containers without production credentials (`docs/architecture.md`, trust
  boundaries) — never deserialize or execute repository content in the API.

## A09:2021 — Security Logging and Monitoring Failures ✅

Breaches go unnoticed without signal.

What we shipped (`logging_config.py`, `presentation/middleware/request_id.py`):

- **Structured JSON logs** with a `request_id` on every line, correlating all
  logs of one request; the id is returned in the `X-Request-ID` header so a
  user bug report can be traced to exact log lines.
- **Log-injection defense**: client-supplied `X-Request-ID` values are only
  accepted if they parse as a UUID — an attacker can't smuggle
  `"\n{fake log line}"` into your logs.
- Security events are logged *server-side* while clients see opaque messages:
  `authentication_failed`, `database_unavailable`, full tracebacks on 500s.
- **What we deliberately do NOT log**: passwords, tokens, request bodies.
  Logging PII/credentials is itself a finding.
- 🔜 The `audit` domain will add immutable audit records (who did what, when)
  for tenant-visible history.

## A10:2021 — Server-Side Request Forgery (SSRF) 📖 / 🔜

The server fetching attacker-controlled URLs — reaching internal services
(cloud metadata endpoints, databases) the attacker can't reach directly.

No feature fetches URLs yet, so there is no surface today. It becomes real the
moment we add **repository scanning by URL** or **webhooks**. Rules we will
apply then (tracked here so we don't forget):

- Allowlist schemes (`https` only) and deny private/link-local ranges
  (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.169.254`).
- Resolve DNS *then* connect to the resolved IP (prevents DNS-rebinding
  time-of-check/time-of-use).
- Fetch from the isolated worker network, never from the API container.

---

## Frontend-specific notes (see `frontend/`)

- **Token storage**: the UI keeps the JWT in `localStorage` for simplicity.
  Study the tradeoff: `localStorage` is readable by any XSS payload, while an
  `HttpOnly` cookie is not (but needs CSRF defenses instead). A production
  hardening pass would move to `HttpOnly; Secure; SameSite=Strict` cookies.
- **XSS (A03 family)**: React escapes all interpolated text by default — we
  never use `dangerouslySetInnerHTML`, so user-controlled names render as
  text, not markup.
- **No secrets in the bundle**: the frontend holds no API keys; it only ever
  uses the caller's own bearer token. Anything shipped to a browser is public.
- **Same-origin API** via nginx proxy (`docker/nginx.conf`) — no permissive
  CORS configuration to get wrong.
