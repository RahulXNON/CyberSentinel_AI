# CyberSentinel AI — Backend Foundations Reference

This is the consolidated reference for Sprint 1, Stories 1–2. Read it before
adding a backend feature. The implementation record remains in
[Story 1](sprints/sprint-1-story-1.md) and
[Story 2](sprints/sprint-1-story-2.md).

## What we have built

CyberSentinel currently has a minimal, production-oriented FastAPI backend:

- A modular Clean Architecture package layout.
- FastAPI application composition and OpenAPI documentation.
- Typed environment configuration through Pydantic Settings.
- Async PostgreSQL engine and request-scoped SQLAlchemy sessions.
- JSON structured logs correlated by `X-Request-ID`.
- Consistent, non-sensitive problem-details errors.
- Liveness and readiness health checks.
- uv-managed virtual environment, deterministic lockfile, and CI quality checks.

It deliberately does **not** yet contain authentication, ORM models, Alembic
migrations, business use cases, or product endpoints.

## Architecture

```mermaid
flowchart LR
  Client --> Middleware["Request ID middleware"]
  Middleware --> Router["FastAPI routes"]
  Router --> Dependencies["Dependency injection"]
  Dependencies --> Settings["Pydantic Settings"]
  Dependencies --> Database["SQLAlchemy async engine"]
  Database --> PostgreSQL[(PostgreSQL)]
  Router --> Errors["Problem-detail handlers"]
  Middleware --> Logs["JSON logs"]
  Errors --> Logs
```

### Clean Architecture boundaries

```text
presentation/     HTTP: routes, request/response schemas, middleware
application/      Use cases: coordinates business work
domain/           Business rules: entities, value objects, policies
infrastructure/   External adapters: PostgreSQL, Redis, OpenAI, GitHub
```

Dependencies point inward. `domain` must not import FastAPI, SQLAlchemy,
environment variables, or SDKs. This makes business/security policy easy to
test and prevents framework decisions from leaking through the application.

## Technologies and why we use them

| Technology | Problem it solves | Why it was chosen | Architecture position |
|---|---|---|---|
| FastAPI | Converts HTTP requests into application calls | Typed APIs, validation, dependency injection, OpenAPI | Presentation |
| uv | Manages Python environments and dependencies | Fast, lockfile-based, avoids global installs | Developer/CI tooling |
| Pydantic Settings | Validates environment configuration | Typed fields, startup failure for invalid config | Startup boundary |
| SQLAlchemy async | Talks to PostgreSQL without blocking request handling | Pools, sessions, transactions, Alembic path | Infrastructure |
| asyncpg | Async PostgreSQL network driver | High-performance async driver for SQLAlchemy | Infrastructure |
| Ruff | Finds style, correctness, and selected security issues | Fast all-in-one linter | Quality tooling |
| Black | Formats code deterministically | Eliminates formatting debates | Quality tooling |
| MyPy strict | Finds type errors before runtime | Stronger guarantees for security-sensitive code | Quality tooling |
| pytest | Tests API contracts and business behavior | Simple, widely adopted Python test runner | Test suite |

## Important files

| File | Responsibility |
|---|---|
| `backend/src/cybersentinel_api/main.py` | Composition root: creates the app, starts/stops shared resources, installs middleware and handlers |
| `settings.py` | `Settings` model; reads and validates environment variables |
| `config.py` | Creates one cached settings object per process |
| `database.py` | Owns async database engine, sessions, connectivity check, graceful disposal |
| `logging.py` | Emits JSON logs and tracks the current request ID |
| `errors.py` | Maps expected/unexpected exceptions into safe public problem responses |
| `presentation/api/dependencies.py` | Provides settings, database, and sessions to routes using FastAPI DI |
| `presentation/middleware/request_id.py` | Validates/generates correlation IDs and returns them to callers |
| `presentation/api/v1/router.py` | Versioned health endpoints |
| `pyproject.toml` | Dependencies and all tool configuration |
| `.env.example` | Safe configuration template; never contains real secrets |
| `uv.lock` | Exact resolved dependency graph; commit it |

## Configuration

Environment variables are process-level values supplied by Docker, a cloud
platform, CI, or a local `.env` file. They keep credentials and deployment
differences out of source code.

```dotenv
ENVIRONMENT=development
LOG_LEVEL=INFO
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/cybersentinel
```

`Settings` accepts `development`, `test`, `staging`, and `production` for
`ENVIRONMENT`. Production cannot start without `DATABASE_URL`.

Rules:

- Copy `.env.example` to `.env` locally; `.env` is ignored by Git.
- Never log, commit, or return credentials, connection URLs, tokens, or keys.
- In deployment, inject secrets through a managed secret store rather than a
  file baked into an image.
- Use a least-privilege PostgreSQL role and TLS-enabled private networking.

## Dependency injection

Dependency injection means a route declares resources it needs, and FastAPI
provides them. A handler does not construct its own database pool.

```text
route -> Depends(get_database_session) -> request-scoped AsyncSession
```

Benefits:

- Tests can replace a dependency with a fake.
- A session is reliably closed after the request.
- Resource ownership is clear.
- Routes stay focused on translating HTTP, not infrastructure setup.

## Database lifecycle

The `Database` object is created once during FastAPI startup. It owns a bounded
connection pool. A route receives a short-lived `AsyncSession` from that pool.
On application shutdown, `dispose()` closes pooled connections cleanly.

Do not create an engine per request: that exhausts PostgreSQL connections and
adds connection latency. Do not use synchronous database I/O in `async def`
routes: it blocks the event loop and degrades all concurrent requests.

## Logging and correlation IDs

Every response receives an `X-Request-ID` header. If a client provides a UUID,
the service reuses it; otherwise it generates a UUID. The same value appears in
JSON logs, allowing support teams to connect one reported error to server logs.

Only valid UUIDs are accepted to prevent untrusted headers from polluting log
fields. Logs include operational metadata, but must exclude request bodies,
authorization headers, tokens, source code, database URLs, and secrets.

## Health checks

| Endpoint | Meaning | Typical consumer | Security note |
|---|---|---|---|
| `GET /api/v1/health` | Process is alive | Load balancer / orchestrator | Returns no dependency details |
| `GET /api/v1/health/ready` | PostgreSQL accepts `SELECT 1` | Internal orchestrator | Restrict externally in production |

Never make liveness depend on PostgreSQL. A database outage should stop new
traffic through readiness; it should not make every API process appear dead and
trigger a restart storm.

## Error handling

The API returns `application/problem+json`, based on RFC 9457. Clients receive
a stable, safe shape:

```json
{
  "type": "https://docs.cybersentinel.ai/problems/service-unavailable",
  "title": "Service unavailable",
  "status": 503,
  "detail": "A required service is currently unavailable.",
  "request_id": "uuid"
}
```

Unexpected exception text and stack traces belong only in server logs. Returning
them to clients aids reconnaissance and can disclose internals or secrets.

## Request sequence: readiness

```mermaid
sequenceDiagram
  participant Monitor
  participant Middleware as Request-ID middleware
  participant Route as Readiness route
  participant DB as Database dependency
  participant PostgreSQL
  Monitor->>Middleware: GET /api/v1/health/ready
  Middleware->>Route: request ID added
  Route->>DB: ping()
  DB->>PostgreSQL: SELECT 1
  PostgreSQL-->>DB: result
  DB-->>Route: reachable
  Route-->>Middleware: 200 {status: ready}
  Middleware-->>Monitor: X-Request-ID response header
```

## Everyday commands

```powershell
# Resolve dependencies and create/update .venv
uv sync --all-groups

# Run the API
uv run uvicorn cybersentinel_api.main:app --app-dir backend/src --reload

# Run the same quality checks used by CI
uv run ruff format --check .
uv run ruff check .
uv run black --check .
uv run mypy backend/src
uv run pytest
```

Expected results: no formatter/linter/type errors; tests pass. With no database
configured, liveness returns `200` and readiness intentionally returns `503`.

## Common mistakes

- Installing libraries globally instead of running `uv sync`.
- Adding FastAPI or SQLAlchemy imports to `domain`.
- Instantiating `Settings` or a database engine repeatedly in route handlers.
- Returning raw exception messages, tracebacks, or database details to callers.
- Logging secrets or arbitrary client-supplied request IDs.
- Equating liveness with readiness.
- Committing `.env` or changing `uv.lock` manually.

## Exercises

1. Write a test proving an invalid `X-Request-ID` is replaced with a valid UUID.
2. Build a test fake for `Database.ping()` and inject it into readiness.
3. Explain how a synchronous query inside an async endpoint affects other users.
4. Identify three values that must never be written to application logs.

## Interview questions

1. What is the composition root of an application?
2. What does dependency injection solve in a FastAPI service?
3. Explain engine, connection pool, and session in SQLAlchemy.
4. Why is Pydantic Settings safer than scattered `os.getenv()` calls?
5. What is the difference between liveness and readiness checks?
6. Why must error responses omit stack traces?
7. How does a correlation ID help investigate a production incident?

## Further reading in this repository

- [Architecture](architecture.md)
- [Database design](database-design.md)
- [API conventions](api-conventions.md)
- [Security baseline](security-baseline.md)
- [Sprint 1, Story 1](sprints/sprint-1-story-1.md)
- [Sprint 1, Story 2](sprints/sprint-1-story-2.md)
