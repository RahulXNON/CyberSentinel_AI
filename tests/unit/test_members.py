"""Role and lifecycle tests for organization membership management."""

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
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'members-test.db'}"
    asyncio.run(_create_schema(database_url))
    settings = Settings(
        environment="test",
        database_url=database_url,
        jwt_secret_key=TEST_JWT_SECRET,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def _signup(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    """Register an account and return (user_id, auth headers)."""
    user_id = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": VALID_PASSWORD, "full_name": "Test User"},
    ).json()["id"]
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": VALID_PASSWORD},
    ).json()["access_token"]
    return str(user_id), {"Authorization": f"Bearer {token}"}


def _create_org(client: TestClient, headers: dict[str, str]) -> str:
    return str(
        client.post(
            "/api/v1/organizations", json={"name": "Acme"}, headers=headers
        ).json()["id"]
    )


def _add(
    client: TestClient,
    headers: dict[str, str],
    org_id: str,
    email: str,
    role: str = "member",
) -> int:
    response = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": email, "role": role},
        headers=headers,
    )
    return response.status_code


def test_owner_adds_member_who_gains_read_access(client: TestClient) -> None:
    """A new member appears on the roster and can read the tenant."""
    _, owner = _signup(client, "owner@example.com")
    _, member = _signup(client, "member@example.com")
    org_id = _create_org(client, owner)

    assert _add(client, owner, org_id, "member@example.com") == 201

    roster = client.get(f"/api/v1/organizations/{org_id}/members", headers=owner).json()
    assert sorted(m["role"] for m in roster) == ["member", "owner"]
    assert (
        client.get(f"/api/v1/organizations/{org_id}", headers=member).status_code == 200
    )


def test_plain_member_cannot_write(client: TestClient) -> None:
    """The member role is read-only: no projects, no roster changes."""
    _, owner = _signup(client, "owner@example.com")
    _, member = _signup(client, "member@example.com")
    _signup(client, "other@example.com")
    org_id = _create_org(client, owner)
    _add(client, owner, org_id, "member@example.com")

    project = client.post(
        f"/api/v1/organizations/{org_id}/projects",
        json={"name": "Blocked"},
        headers=member,
    )
    assert project.status_code == 403

    assert _add(client, member, org_id, "other@example.com") == 403


def test_only_owner_grants_admin(client: TestClient) -> None:
    """Admins can add members but cannot mint other admins."""
    _, owner = _signup(client, "owner@example.com")
    _, admin = _signup(client, "admin@example.com")
    _signup(client, "third@example.com")
    org_id = _create_org(client, owner)
    assert _add(client, owner, org_id, "admin@example.com", role="admin") == 201

    assert _add(client, admin, org_id, "third@example.com", role="admin") == 403
    assert _add(client, admin, org_id, "third@example.com", role="member") == 201

    admin_project = client.post(
        f"/api/v1/organizations/{org_id}/projects",
        json={"name": "Admin Project"},
        headers=admin,
    )
    assert admin_project.status_code == 201


def test_duplicate_and_unknown_members_are_rejected(client: TestClient) -> None:
    """Adding an existing member conflicts; unknown emails read as absent."""
    _, owner = _signup(client, "owner@example.com")
    _signup(client, "member@example.com")
    org_id = _create_org(client, owner)
    _add(client, owner, org_id, "member@example.com")

    assert _add(client, owner, org_id, "member@example.com") == 409
    assert _add(client, owner, org_id, "ghost@example.com") == 404


def test_removed_member_loses_access(client: TestClient) -> None:
    """Revoking a membership closes the tenant to that account."""
    _, owner = _signup(client, "owner@example.com")
    member_id, member = _signup(client, "member@example.com")
    org_id = _create_org(client, owner)
    _add(client, owner, org_id, "member@example.com")

    response = client.delete(
        f"/api/v1/organizations/{org_id}/members/{member_id}", headers=owner
    )

    assert response.status_code == 204
    assert (
        client.get(f"/api/v1/organizations/{org_id}", headers=member).status_code == 404
    )


def test_owner_cannot_be_removed(client: TestClient) -> None:
    """No role, including the owner themselves, may remove the owner."""
    owner_id, owner = _signup(client, "owner@example.com")
    _, admin = _signup(client, "admin@example.com")
    org_id = _create_org(client, owner)
    _add(client, owner, org_id, "admin@example.com", role="admin")

    for headers in (admin, owner):
        response = client.delete(
            f"/api/v1/organizations/{org_id}/members/{owner_id}", headers=headers
        )
        assert response.status_code == 403


def test_member_can_leave(client: TestClient) -> None:
    """A non-owner may remove their own membership."""
    _, owner = _signup(client, "owner@example.com")
    member_id, member = _signup(client, "member@example.com")
    org_id = _create_org(client, owner)
    _add(client, owner, org_id, "member@example.com")

    response = client.delete(
        f"/api/v1/organizations/{org_id}/members/{member_id}", headers=member
    )

    assert response.status_code == 204
    assert client.get("/api/v1/organizations", headers=member).json() == []
