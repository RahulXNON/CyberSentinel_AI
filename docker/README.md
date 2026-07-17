# Container assets

- `api.Dockerfile` — multi-stage build for the FastAPI backend. The builder
  stage resolves locked dependencies with `uv sync --frozen`; the runtime stage
  is a slim Python image that runs uvicorn as a non-root user on port 8000.

Build context is the repository root (see the root `docker-compose.yml`):

```powershell
docker compose up -d --build
```

The image contains only the resolved virtualenv and `backend/src`. Tests,
docs, and tooling are excluded via the root `.dockerignore`.
