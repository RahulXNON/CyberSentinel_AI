# CyberSentinel AI

CyberSentinel AI is an AI-powered application-security SaaS. It will combine
secure multi-tenant project management, application-security scanning, OWASP
learning labs, and AI-assisted security guidance.

## Current sprint

Sprint 1, Story 1 establishes the Python/FastAPI project foundation. It exposes
only a liveness endpoint; authentication and product features are intentionally
out of scope.

## Repository layout

```text
backend/                FastAPI source package and architecture boundaries
frontend/               Reserved for the future React application
tests/                  Automated tests, separated from production code
scripts/                Repeatable local-developer commands
docker/                 Container build assets (API Dockerfile)
.github/workflows/      Continuous-integration checks
docs/                   Product and engineering decisions
apps/ and infra/        Sprint 0 compatibility directories; will be migrated deliberately
```

## Prerequisites

- Docker Desktop with Docker Compose v2
- Python 3.12, 3.13, or 3.14
- Node.js 22+ and npm 10+
- [uv](https://docs.astral.sh/uv/) 0.5+

## Backend quick start

```powershell
uv sync --all-groups
uv run uvicorn cybersentinel_api.main:app --app-dir backend/src --reload
```

Visit `http://127.0.0.1:8000/health`. The expected response is
`{"status":"ok"}`. Run the quality gate with:

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy backend/src
uv run pytest
```

`/api/v1/health` is a public liveness check. `/api/v1/health/ready` verifies
database connectivity and returns `503` until `DATABASE_URL` is configured and
reachable. Keep readiness checks on internal infrastructure networks in a
deployed environment.

## Docker Compose (full stack)

The compose file lives at the repository root so Compose picks up the root
`.env` automatically.

1. Copy `.env.example` to `.env` and replace the development-only values.
2. Build and start all services (web UI, API, PostgreSQL, Redis):

   ```powershell
   docker compose up -d --build
   ```

3. Verify the service state:

   ```powershell
   docker compose ps
   curl http://127.0.0.1:8000/api/v1/health
   curl http://127.0.0.1:8000/api/v1/health/ready
   ```

Open the web UI at `http://localhost:3000`. The API is served on
`localhost:8000` (Swagger at `/docs`), PostgreSQL on `localhost:5432`, and
Redis on `localhost:6379` for local development only. Never expose the
database or cache ports in production.

## Frontend development (optional, outside Docker)

```powershell
cd frontend
npm install
npm run dev     # Vite dev server on :5173, proxies /api to :8000
```

## Documentation

- [OWASP Top 10 — learned through this codebase](docs/owasp-top-10.md)
- [Sprint 0 plan](docs/sprints/sprint-0.md)
- [Architecture](docs/architecture.md)
- [Database design](docs/database-design.md)
- [API conventions](docs/api-conventions.md)
- [Security baseline](docs/security-baseline.md)
- [Backend foundations reference](docs/backend-foundations-reference.md)
- [Sprint 1, Story 1](docs/sprints/sprint-1-story-1.md)
- [Sprint 1, Story 2](docs/sprints/sprint-1-story-2.md)

## License

Proprietary. All rights reserved.
