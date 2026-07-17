"""Tenant-boundary tests for organizations and projects."""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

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
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'org-test.db'}"
    asyncio.run(_create_schema(database_url))
    settings = Settings(
        environment="test",
        database_url=database_url,
        jwt_secret_key=TEST_JWT_SECRET,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": VALID_PASSWORD, "full_name": "Test User"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": VALID_PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_org(client: TestClient, headers: dict[str, str], name: str) -> str:
    response = client.post(
        "/api/v1/organizations", json={"name": name}, headers=headers
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def test_create_organization_makes_caller_owner(client: TestClient) -> None:
    """Creating a tenant grants the creator the owner role."""
    headers = _auth_headers(client, "owner@example.com")

    response = client.post(
        "/api/v1/organizations", json={"name": "Acme Security"}, headers=headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Acme Security"
    assert body["role"] == "owner"


def test_list_organizations_only_shows_memberships(client: TestClient) -> None:
    """Users see their own tenants and nothing else."""
    alice = _auth_headers(client, "alice@example.com")
    bob = _auth_headers(client, "bob@example.com")
    _create_org(client, alice, "Alice Org")

    assert len(client.get("/api/v1/organizations", headers=alice).json()) == 1
    assert client.get("/api/v1/organizations", headers=bob).json() == []


def test_non_member_cannot_see_organization(client: TestClient) -> None:
    """Membership gates reads; outsiders get an indistinguishable 404."""
    alice = _auth_headers(client, "alice@example.com")
    bob = _auth_headers(client, "bob@example.com")
    org_id = _create_org(client, alice, "Alice Org")

    assert (
        client.get(f"/api/v1/organizations/{org_id}", headers=alice).status_code == 200
    )
    assert client.get(f"/api/v1/organizations/{org_id}", headers=bob).status_code == 404


def test_project_crud_lifecycle(client: TestClient) -> None:
    """Owner can create, read, update, and delete a project."""
    headers = _auth_headers(client, "owner@example.com")
    org_id = _create_org(client, headers, "Acme")
    base = f"/api/v1/organizations/{org_id}/projects"

    created = client.post(
        base, json={"name": "Payments API", "description": "Core"}, headers=headers
    )
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]
    assert created.json()["organization_id"] == org_id

    listed = client.get(base, headers=headers)
    assert [p["id"] for p in listed.json()] == [project_id]

    updated = client.patch(
        f"{base}/{project_id}",
        json={"description": "Handles card data"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Handles card data"
    assert updated.json()["name"] == "Payments API"

    assert client.delete(f"{base}/{project_id}", headers=headers).status_code == 204
    assert client.get(f"{base}/{project_id}", headers=headers).status_code == 404


def test_projects_never_leak_across_tenants(client: TestClient) -> None:
    """A known project id is useless outside its own organization."""
    alice = _auth_headers(client, "alice@example.com")
    bob = _auth_headers(client, "bob@example.com")
    alice_org = _create_org(client, alice, "Alice Org")
    bob_org = _create_org(client, bob, "Bob Org")

    project_id = client.post(
        f"/api/v1/organizations/{alice_org}/projects",
        json={"name": "Secret Project"},
        headers=alice,
    ).json()["id"]

    # Bob cannot reach the project through Alice's org (no membership)...
    assert (
        client.get(
            f"/api/v1/organizations/{alice_org}/projects/{project_id}", headers=bob
        ).status_code
        == 404
    )
    # ...nor through his own org (tenant filter), even knowing the id.
    assert (
        client.get(
            f"/api/v1/organizations/{bob_org}/projects/{project_id}", headers=bob
        ).status_code
        == 404
    )


def test_project_endpoints_require_authentication(client: TestClient) -> None:
    """Anonymous callers are rejected before any tenant logic runs."""
    org_id = uuid4()

    assert client.get(f"/api/v1/organizations/{org_id}/projects").status_code == 401
    assert client.post("/api/v1/organizations", json={"name": "X"}).status_code == 401


def test_unknown_project_returns_404(client: TestClient) -> None:
    """A missing project id inside a valid tenant yields 404 problem+json."""
    headers = _auth_headers(client, "owner@example.com")
    org_id = _create_org(client, headers, "Acme")

    response = client.get(
        f"/api/v1/organizations/{org_id}/projects/{uuid4()}", headers=headers
    )

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
