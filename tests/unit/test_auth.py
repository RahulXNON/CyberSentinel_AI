"""End-to-end tests for the identity endpoints against SQLite."""

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine

from cybersentinel_api.infrastructure.db.models import Base
from cybersentinel_api.main import create_app
from cybersentinel_api.settings import Settings

TEST_JWT_SECRET = "unit-test-signing-secret-0123456789abcdef"
VALID_PASSWORD = "a-long-enough-password"


async def _create_schema(database_url: str) -> None:
    engine = create_async_engine(database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    await engine.dispose()


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Serve an isolated app over a fresh file-backed SQLite database."""
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'auth-test.db'}"
    asyncio.run(_create_schema(database_url))
    settings = Settings(
        environment="test",
        database_url=database_url,
        jwt_secret_key=TEST_JWT_SECRET,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def _register(client: TestClient, email: str = "ada@example.com") -> dict[str, str]:
    payload = {
        "email": email,
        "password": VALID_PASSWORD,
        "full_name": "Ada Lovelace",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return payload


def test_register_returns_public_account(client: TestClient) -> None:
    """Registration succeeds and never reflects credential material."""
    _register(client)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "grace@example.com",
            "password": VALID_PASSWORD,
            "full_name": "Grace Hopper",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "grace@example.com"
    assert body["is_active"] is True
    assert "password" not in response.text
    assert "password_hash" not in body


def test_register_duplicate_email_conflicts(client: TestClient) -> None:
    """The same email cannot be registered twice, regardless of case."""
    _register(client)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ADA@example.com",
            "password": VALID_PASSWORD,
            "full_name": "Ada Again",
        },
    )

    assert response.status_code == 409
    assert response.headers["content-type"] == "application/problem+json"


def test_register_rejects_short_password(client: TestClient) -> None:
    """Passwords below the minimum length fail validation."""
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ada@example.com",
            "password": "short",
            "full_name": "Ada Lovelace",
        },
    )

    assert response.status_code == 422


def test_login_issues_bearer_token(client: TestClient) -> None:
    """Valid credentials return a usable access token."""
    payload = _register(client)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["access_token"]


def test_login_rejects_wrong_password(client: TestClient) -> None:
    """Bad credentials produce an opaque 401 problem response."""
    payload = _register(client)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": payload["email"], "password": "wrong-password-attempt"},
    )

    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"
    assert "WWW-Authenticate" in response.headers


def test_login_rejects_unknown_email(client: TestClient) -> None:
    """Unknown accounts fail identically to wrong passwords."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": VALID_PASSWORD},
    )

    assert response.status_code == 401


def test_me_returns_authenticated_account(client: TestClient) -> None:
    """A valid bearer token identifies its account."""
    payload = _register(client)
    token = client.post(
        "/api/v1/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    ).json()["access_token"]

    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["email"] == payload["email"]


def test_me_requires_token(client: TestClient) -> None:
    """Missing or garbage tokens are rejected with 401."""
    assert client.get("/api/v1/auth/me").status_code == 401

    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401
