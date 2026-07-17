# Sprint 1 — Story 2: backend configuration and operational foundation

## Goal

This story turns the Story 1 FastAPI skeleton into an operable service. It adds
typed environment configuration, asynchronous PostgreSQL wiring, structured
logging, dependency injection, health checks, and safe API error responses. It
does **not** add authentication, models, migrations, or business endpoints.

## Technologies: problem, choice, and placement

### FastAPI

FastAPI receives HTTP requests and maps them to typed Python functions. It was
chosen over Flask because it natively provides type-driven validation, OpenAPI
documentation, and dependency injection. It is the outer **presentation** layer
and must not contain business rules or SQL.

### Pydantic Settings

Environment values are strings and can be absent or malformed. `BaseSettings`
loads them once from the process environment (and local `.env` for development),
validates their type and allowed values, and exposes one `Settings` object. This
is safer than calling `os.getenv` throughout the code. It belongs at the
application startup boundary.

### SQLAlchemy async plus asyncpg

PostgreSQL calls wait on the network. The async SQLAlchemy engine, powered by
the `asyncpg` PostgreSQL driver, releases the event loop while waiting, allowing
other requests to progress. SQLAlchemy is used over raw driver calls because it
provides a pool, transactions, sessions, and a path to Alembic migrations. It
belongs in **infrastructure**, behind injected dependencies.

### Structured logging

Plain text logs are hard to query across many container instances. JSON logs
make fields such as level, timestamp, environment, and request ID searchable in
central tools. The standard library is sufficient now; an external logging
service is unnecessary until deployment.

## Architecture

```mermaid
flowchart LR
  Client --> Middleware["Request ID middleware"]
  Middleware --> API["FastAPI router"]
  API --> DI["FastAPI dependencies"]
  DI --> Settings["Pydantic Settings"]
  DI --> DB["SQLAlchemy async Database"]
  DB --> Postgres[(PostgreSQL)]
  API --> Errors["Problem-detail handlers"]
  Middleware --> Logs["JSON structured logs"]
  Errors --> Logs
```

## Readiness sequence

```mermaid
sequenceDiagram
  participant K as Kubernetes / monitor
  participant M as Request ID middleware
  participant R as FastAPI readiness route
  participant D as Injected Database
  participant P as PostgreSQL
  K->>M: GET /api/v1/health/ready
  M->>R: validated request ID
  R->>D: ping()
  D->>P: SELECT 1
  P-->>D: result
  D-->>R: success
  R-->>M: {status: ready}
  M-->>K: 200 + X-Request-ID
```

If the database is absent or unreachable, the route returns a generic `503`
problem response; implementation details remain in logs.

## Files and line-by-line walkthrough

### `settings.py`

- Imports define a restricted set of environment and log-level values.
- `Settings` inherits `BaseSettings`, so field names map to environment
  variables such as `DATABASE_URL`.
- `model_config` enables `.env` locally, uses UTF-8, ignores unrelated
  variables, and treats variable names case-insensitively for developer
  ergonomics.
- The three typed fields declare safe defaults. `database_url` is optional only
  outside production so liveness can operate before database setup.
- The `after` validator rejects a production configuration without PostgreSQL.

### `config.py`

- `lru_cache` makes `get_settings()` construct exactly one validated settings
  object per process. This avoids divergent configuration reads.

### `database.py`

- `Database` owns the application-wide engine and its connection pool.
- `pool_pre_ping` detects stale pooled connections; pool size and overflow give
  bounded concurrency rather than unlimited database connections.
- `session()` yields one `AsyncSession` and its context manager closes it after
  use. `expire_on_commit=False` keeps freshly written values usable in the same
  request.
- `ping()` runs only `SELECT 1`; it does not expose schema/data.
- `dispose()` closes all pooled connections during graceful shutdown.

### `logging.py` and request-ID middleware

- The `ContextVar` attaches one request ID to logs from the current async task.
- `JsonFormatter` emits timestamp, severity, logger, message, request ID, and
  exception trace only to the server log stream.
- Middleware validates client IDs as UUIDs or creates a UUID, stores it on the
  request, returns it in `X-Request-ID`, and resets the context afterwards.

### `errors.py`

- `ProblemDetail` defines the stable client-facing error contract.
- `problem_response()` serializes it with `application/problem+json` and never
  includes stack traces.
- Specific handlers normalize HTTP, validation, and database-unavailable
  errors. The catch-all handler logs the exception and returns a generic 500.
- `register_exception_handlers()` is invoked only at the application composition
  root, making policy global and consistent.

### `dependencies.py`, `router.py`, and `main.py`

- Dependencies retrieve resources created during startup; they do not create a
  database pool per request.
- `get_database_session()` is the future route dependency for transactional
  application work. `get_database()` supports the lightweight readiness check.
- The liveness handler has no dependency and returns only process status. The
  readiness handler asks the injected database to ping PostgreSQL.
- `create_app()` is the composition root. Its lifespan creates resources at
  startup, disposes them at shutdown, installs logging/middleware/errors, and
  registers versioned routes.

## Production practices and security

- Inject secrets through a platform secret manager; `.env` is local only and is
  ignored by Git.
- Use TLS to PostgreSQL, a least-privilege database role, private networking,
  and connection limits appropriate to the database plan.
- Do not log headers, query strings, request bodies, database URLs, JWTs, or
  exception text that may contain secrets.
- Keep `/health` public only if required. Restrict `/health/ready` to internal
  infrastructure because it reveals dependency availability.
- Use readiness to stop traffic during a dependency outage; use liveness only
  to restart a dead process. Do not make liveness depend on PostgreSQL, or an
  outage can cause a restart storm.

## Commands and expected output

```powershell
uv sync --all-groups
uv run ruff format --check .
uv run ruff check .
uv run black --check .
uv run mypy backend/src
uv run pytest
uv run uvicorn cybersentinel_api.main:app --app-dir backend/src --reload
```

The quality commands should report no formatting, lint, or type issues. Pytest
should report two passing tests. `GET /api/v1/health` returns `200` and
`{"status":"ok"}`. Without a configured database,
`GET /api/v1/health/ready` returns `503` and a problem-details JSON response.

## Common mistakes

- Creating an engine or session inside every route handler.
- Using a synchronous database driver in `async def` route handlers.
- Returning a database exception or connection URL to callers.
- Treating liveness and readiness as interchangeable.
- Trusting arbitrary request-ID headers and placing them directly in logs.
- Calling `Settings()` repeatedly instead of using the injected startup object.

## Exercises

1. Add a test that an invalid `X-Request-ID` is replaced with a UUID.
2. Explain why a readiness failure must not change liveness to `503`.
3. Add a test-only fake `Database` dependency whose `ping()` succeeds.

## Interview questions

1. What is dependency injection, and how does FastAPI implement it?
2. Why is an async database driver useful in an async web server?
3. What is the difference between a database engine, connection pool, and
   session?
4. Why must public API errors not include stack traces?
5. What operational problem does a correlation ID solve?

## Suggested commit

`feat: add backend configuration and health foundation`

## Next story preview

Story 3 can add PostgreSQL migrations with Alembic and the first persistence
model, after defining the authentication and tenant-boundary requirements.
