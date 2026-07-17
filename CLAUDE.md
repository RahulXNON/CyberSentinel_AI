# CyberSentinel AI — Project Context

AI-powered application-security SaaS (multi-tenant project management, AppSec
scanning, OWASP learning labs, AI security guidance). Currently: FastAPI
foundation + identity (register/login/JWT) + organizations/projects CRUD with
the multi-tenant boundary. No scans/learning/AI features yet.

## API surface (all under /api/v1; Swagger at /docs)

- `GET /health`, `GET /health/ready` — liveness / DB readiness (503 problem+json on failure)
- `POST /auth/register` — 201; body {email, password ≥12 chars, full_name}; 409 on duplicate
- `POST /auth/login` — {email, password} → {access_token, token_type, expires_in}; opaque 401
- `GET /auth/me` — requires `Authorization: Bearer <token>`; returns account
- `POST /organizations` — 201; {name}; creator becomes owner. `GET /organizations` — caller's orgs with role
- `GET /organizations/{org_id}` — member-only; non-members get 404 (never 403, no tenant enumeration)
- `POST|GET /organizations/{org_id}/projects`, `GET|PATCH|DELETE .../projects/{project_id}` —
  reads need membership; writes need owner/admin role (403 for plain members)
- `GET|POST /organizations/{org_id}/members`, `DELETE .../members/{user_id}` — roster readable
  by any member; add needs owner/admin ({email, role: member|admin}; granting admin needs owner;
  409 duplicate, 404 unknown email); owner can never be removed; non-owners may remove themselves (leave)

## Stack

- Backend: Python 3.14, FastAPI, SQLAlchemy 2 (async) + asyncpg, pydantic-settings, uvicorn
- Auth: PyJWT (HS256 access tokens, 1h TTL), pwdlib[argon2] hashing, Alembic migrations
- Frontend: React 18 + TypeScript + Vite + react-router in `frontend/`; served by
  nginx in Docker (`web` service, port 3000) which proxies `/api` to the api
  container (same-origin, no CORS). Token in localStorage (documented tradeoff).
- Infra: PostgreSQL 16, Redis 7, Docker Compose (root `docker-compose.yml`)
- Tooling: uv (deps), ruff (format+lint), black, mypy --strict, pytest; npm/vite for frontend
- `apps/`, `infra/` are placeholders.

## Learning mission (IMPORTANT)

The user built this project to **learn the OWASP Top 10**. `docs/owasp-top-10.md`
maps every category to real code in this repo (vulnerable vs. shipped pattern +
file references). Whenever a new feature touches a security concern, update that
document with an example from the new code and explain decisions in OWASP terms.

## Layout

- `backend/src/cybersentinel_api/` — the API package (src layout, on PYTHONPATH via pytest/Docker; not pip-installed)
  - `main.py` — `create_app()` composition root + lifespan (logging, DB engine)
  - `settings.py` / `config.py` — pydantic Settings from env/.env; `get_settings()` is lru_cached
  - `database.py` — `Database` class owns async engine + sessionmaker (`ping()`, `session()`, `dispose()`)
  - `errors.py` — RFC 9457 problem+json handlers; `DatabaseUnavailableError` → 503
  - `logging_config.py` — JSON logs with request_id ContextVar
  - `presentation/api/v1/router.py` — health routes + includes auth router
  - `presentation/api/v1/auth.py` / `schemas.py` — auth endpoints + pydantic contracts
  - `presentation/api/dependencies.py` — settings/DB/session providers, `get_token_service`, `get_auth_service`, `get_current_user` (HTTPBearer)
  - `presentation/middleware/request_id.py` — X-Request-ID (UUID-validated) correlation
  - `application/identity/security.py` — argon2 hashing (timing-equalized verify), `TokenService` (JWT issue/decode)
  - `application/identity/service.py` — `AuthService` (register/login/get_active_user; emails normalized lowercase)
  - `application/organizations/service.py` — `OrganizationService`; owns `require_membership` /
    `require_write_membership` (roles: owner/admin/member; WRITE_ROLES = owner+admin) plus
    member management (list_members/add_member/remove_member)
  - `application/projects/service.py` — `ProjectService`; every op verifies membership first;
    repo queries always filter by organization_id before id
  - `infrastructure/db/models.py` — `Base`, `UserModel`, `OrganizationModel`, `OrganizationMembershipModel` (unique org+user), `ProjectModel`
  - `infrastructure/db/repositories/` — users.py, organizations.py, projects.py
- `backend/alembic/` + root `alembic.ini` — async migrations; env.py reads DATABASE_URL env var; container CMD runs `alembic upgrade head` before uvicorn
- `tests/unit/` — test_health.py (3), test_auth.py (8), test_organizations.py (7), test_members.py (7); run against file-backed SQLite via aiosqlite; schema via `Base.metadata.create_all`
- `docker/api.Dockerfile` — multi-stage uv build, non-root, port 8000, migrations on start
- `docker/web.Dockerfile` + `docker/nginx.conf` — node build stage → nginx static serve,
  `/api` proxied to api:8000, SPA fallback via try_files
- `frontend/src/` — api.ts (typed client, problem+json errors), auth.tsx (context;
  restores session via /auth/me), pages/ (LoginPage, OrgsPage, OrgDetailPage);
  role-aware UI is cosmetic only — the API re-checks roles server-side
- `docs/` — architecture, database-design, api-conventions, security-baseline, sprint notes

## Commands (Windows; venv at .venv)

```powershell
# Full stack (needs .env copied from .env.example with real passwords)
docker compose up -d --build     # api :8000, postgres :5432, redis :6379
# Local dev API
uv run uvicorn cybersentinel_api.main:app --app-dir backend/src --reload
# Quality gate (CI runs the same in .github/workflows/quality.yml)
uv run ruff format --check .; uv run ruff check .; uv run black --check .; uv run mypy backend/src; uv run pytest
```

If `uv` is not on PATH, use `.venv\Scripts\python.exe -m pytest` etc.

## Conventions & decisions

- Compose file must stay at repo root: Compose resolves `.env` relative to the
  compose file, which is why the old `infra/docker-compose.yml` broke (vars
  like POSTGRES_PASSWORD never resolved). Redis healthcheck also needs
  REDIS_PASSWORD exported as a container env var, not just interpolated.
- Errors returned to clients are always problem+json and never leak internals;
  DB failures on `/health/ready` must map to 503 (`DatabaseUnavailableError`),
  never 500.
- Settings are injected via `app.dependency_overrides[get_application_settings]`
  in `create_app()`; tests build isolated apps with `create_app(Settings(...))`.
- Architecture: modular monolith organized by domain (identity, organizations,
  projects, scans, learning, ai, billing, notifications, audit). Routers only
  translate HTTP; services own rules; repositories own persistence. Every
  tenant record carries `organization_id`; scanners run in isolated workers;
  AI output is untrusted. Celery planned for async work.
- mypy is strict on `backend/src`; ruff selects E,F,I,B,UP,S. Requires-python
  >=3.12,<3.15; `.python-version` = 3.14; CI uses uv on 3.14.
- Never commit `.env`; example values live in `.env.example`.
- JWT_SECRET_KEY: optional in dev (auth 500s via ConfigurationError if used
  unset), required + ≥32 chars in production; compose requires it from `.env`.
- Auth failures are opaque (single 401 shape, WWW-Authenticate: Bearer,
  timing-equalized password verify) to prevent account enumeration.
- email-validator rejects non-deliverable TLDs like `.local` — use example.com
  in manual tests.
- New migrations: `alembic -c alembic.ini revision -m "..."` then hand-edit;
  ids are sequential (0001, 0002…).
- Tenant boundary: services derive access from `OrganizationService.require_membership`,
  never from client-supplied org ids; non-membership → `NotFoundError` (404),
  insufficient role → `PermissionDeniedError` (403).
- After committing a row with server-generated onupdate columns (e.g. project
  `updated_at`), call `session.refresh(obj)` before serializing, or pydantic's
  attribute access triggers MissingGreenlet.
