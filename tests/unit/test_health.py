"""Tests for the public system-health endpoint."""

from fastapi.testclient import TestClient

from cybersentinel_api.main import app, create_app
from cybersentinel_api.settings import Settings


def test_healthcheck_returns_ok() -> None:
    """The service exposes a stable liveness contract."""
    client = TestClient(app)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_returns_service_unavailable_without_database() -> None:
    """Readiness fails safely when the database has not been configured."""
    client = TestClient(app)

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Service unavailable"


def test_readiness_returns_service_unavailable_when_database_unreachable() -> None:
    """Readiness reports 503, not 500, when PostgreSQL cannot be reached."""
    settings = Settings(
        environment="test",
        database_url="postgresql+asyncpg://user:secret@127.0.0.1:9/unreachable",
    )
    client = TestClient(create_app(settings))

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["title"] == "Service unavailable"
