# Sprint 1 — Story 1: project foundation

## Objective and scope

Create the smallest production-quality FastAPI foundation. The only runtime
behavior is `GET /api/v1/health`; it proves application composition, versioned
routing, and testing without prematurely creating authentication, persistence,
or product domains.

## Architecture and decisions

`backend/src/cybersentinel_api/main.py` is the composition root: it creates the
FastAPI application and registers versioned presentation routes. The
`presentation` layer adapts HTTP only. `application` will hold use cases,
`domain` will hold framework-independent security business rules, and
`infrastructure` will hold PostgreSQL, Redis, AI, and third-party adapters.
Dependencies point inward: domain code must not import FastAPI or SQLAlchemy.

This separation makes authorization and scanning logic testable without web
servers or databases, and keeps provider changes from leaking into business
rules.

## Folder guide

| Path | Purpose |
|---|---|
| `backend/src/cybersentinel_api` | Installable Python application package |
| `presentation` | FastAPI routers, request/response schemas, dependencies |
| `application` | Future use cases and orchestration |
| `domain` | Future entities, value objects, and policies |
| `infrastructure` | Future database, queue, and external integrations |
| `frontend` | Reserved React client boundary |
| `tests` | Black-box and unit tests outside production source |
| `scripts` | Reviewed repeatable developer/CI utilities |
| `.github/workflows` | Pull-request and main-branch quality gate |
| `docker` | Reserved tested container assets |

## Tooling rationale

- **uv** resolves dependencies, creates `.venv`, and runs tools from a locked
  environment. It replaces ad-hoc global `pip` installs.
- **Ruff** quickly enforces correctness, import ordering, modern Python, and
  selected security checks.
- **Black** provides deterministic formatting, reducing review noise.
- **MyPy** in strict mode catches incorrect types before runtime.
- **pytest** gives a fast regression test runner; `TestClient` tests the API
  contract without opening a network port.
- **GitHub Actions** runs the same checks in a clean Linux environment.

## Security considerations

The health endpoint returns only a fixed liveness value. It intentionally does
not report database state, package versions, hostnames, or secrets—details that
assist reconnaissance. Do not turn it into an unauthenticated diagnostics dump.
Future readiness checks should be restricted to trusted orchestration networks.

## Commands and expected output

```powershell
uv sync --all-groups
uv run pytest
uv run ruff check .
uv run mypy backend/src
```

The test command should report one passing test. Ruff and MyPy should finish
with no findings. Start the API with `uv run uvicorn cybersentinel_api.main:app
--app-dir backend/src --reload`; a `GET /api/v1/health` returns HTTP 200 and
`{"status":"ok"}`.

## Common mistakes

- Installing dependencies globally instead of using `uv sync`.
- Importing FastAPI, SQLAlchemy, or environment variables in `domain`.
- Returning exception details, configuration, or dependency status from a public
  health route.
- Skipping formatter checks locally and relying solely on CI.
- Adding application features before Story 2 defines authentication boundaries.

## Exercises

1. Add a failing test for an unsupported HTTP method on `/api/v1/health`.
2. Explain why a readiness check should differ from this liveness check.
3. Identify an infrastructure dependency that must never be imported by domain
   code and explain why.

## Interview questions

1. What is a composition root, and why is it useful in FastAPI?
2. How does Clean Architecture control dependency direction?
3. Why can a detailed health endpoint create a security risk?
4. What is the value of strict static type checking in a Python backend?

## Suggested commit

`chore: establish FastAPI project foundation`

## Next story preview

Story 2 should introduce typed configuration and environment validation before
authentication or database connectivity is implemented.
