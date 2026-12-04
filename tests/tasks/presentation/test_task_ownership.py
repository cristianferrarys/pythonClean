"""Two real users (register + login through /auth) must never see each other's tasks."""

import pytest
from fastapi.testclient import TestClient

from app.auth.infrastructure.fake_password_hasher import FakePasswordHasher
from app.auth.infrastructure.fake_token_service import FakeTokenService
from app.auth.infrastructure.in_memory_user_repository import InMemoryUserRepository
from app.auth.presentation.dependencies import (
    get_password_hasher,
    get_token_service,
    get_user_repository,
)
from app.main import create_app
from app.shared.infrastructure.in_memory_unit_of_work import InMemoryUnitOfWork
from app.shared.presentation.dependencies import get_unit_of_work
from app.tasks.infrastructure.fake_weather_provider import FakeWeatherProvider
from app.tasks.infrastructure.in_memory_task_repository import InMemoryTaskRepository
from app.tasks.presentation.dependencies import get_task_repository, get_weather_provider


@pytest.fixture
def client():
    app = create_app()
    users, tasks = InMemoryUserRepository(), InMemoryTaskRepository()
    app.dependency_overrides[get_user_repository] = lambda: users
    app.dependency_overrides[get_task_repository] = lambda: tasks
    app.dependency_overrides[get_unit_of_work] = InMemoryUnitOfWork
    app.dependency_overrides[get_password_hasher] = FakePasswordHasher
    app.dependency_overrides[get_token_service] = FakeTokenService
    app.dependency_overrides[get_weather_provider] = lambda: FakeWeatherProvider(None)
    return TestClient(app)


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": "correct-horse"})
    token = client.post(
        "/auth/token", data={"username": email, "password": "correct-horse"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def alice(client):
    return _auth_headers(client, "alice@example.com")


@pytest.fixture
def bob(client):
    return _auth_headers(client, "bob@example.com")


def _create(client, headers, title):
    return client.post("/tasks", json={"title": title}, headers=headers).json()


def test_each_user_lists_only_their_own_tasks(client, alice, bob):
    _create(client, alice, "Alice 1")
    _create(client, alice, "Alice 2")
    _create(client, bob, "Bob 1")

    alice_titles = sorted(t["title"] for t in client.get("/tasks", headers=alice).json())
    bob_titles = [t["title"] for t in client.get("/tasks", headers=bob).json()]

    assert alice_titles == ["Alice 1", "Alice 2"]
    assert bob_titles == ["Bob 1"]


def test_user_cannot_complete_someone_elses_task(client, alice, bob):
    alices_task = _create(client, alice, "Alice's secret plan")

    response = client.patch(f"/tasks/{alices_task['id']}/complete", headers=bob)

    # 404, not 403: Bob must not even learn that the task exists.
    assert response.status_code == 404
    still_pending = client.get("/tasks", headers=alice).json()[0]
    assert still_pending["completed"] is False


def test_owner_can_complete_their_task(client, alice):
    task = _create(client, alice, "Mine")

    response = client.patch(f"/tasks/{task['id']}/complete", headers=alice)

    assert response.status_code == 200
    assert response.json()["completed"] is True


def test_owner_can_delete_their_task(client, alice):
    task = _create(client, alice, "Mine")

    response = client.delete(f"/tasks/{task['id']}", headers=alice)

    assert response.status_code == 204
    assert client.get("/tasks", headers=alice).json() == []


def test_user_cannot_delete_someone_elses_task(client, alice, bob):
    alices_task = _create(client, alice, "Alice's secret plan")

    response = client.delete(f"/tasks/{alices_task['id']}", headers=bob)

    # 404, not 403: Bob must not even learn that the task exists.
    assert response.status_code == 404
    assert len(client.get("/tasks", headers=alice).json()) == 1


def test_owner_can_rename_their_task(client, alice):
    task = _create(client, alice, "Mine")

    response = client.patch(
        f"/tasks/{task['id']}",
        json={"title": "  New title  "},
        headers=alice,
    )

    assert response.status_code == 200
    assert response.json()["title"] == "New title"


def test_user_cannot_rename_someone_elses_task(client, alice, bob):
    alices_task = _create(client, alice, "Alice's secret plan")

    response = client.patch(
        f"/tasks/{alices_task['id']}",
        json={"title": "Hacked"},
        headers=bob,
    )

    assert response.status_code == 404
    assert client.get("/tasks", headers=alice).json()[0]["title"] == "Alice's secret plan"


def test_rename_with_blank_title_is_rejected(client, alice):
    task = _create(client, alice, "Mine")

    response = client.patch(
        f"/tasks/{task['id']}",
        json={"title": "   "},
        headers=alice,
    )

    assert response.status_code == 422
