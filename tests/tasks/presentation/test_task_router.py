from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.shared.infrastructure.in_memory_unit_of_work import InMemoryUnitOfWork
from app.tasks.infrastructure.in_memory_task_repository import InMemoryTaskRepository
from app.tasks.presentation.dependencies import get_task_repository, get_unit_of_work


@pytest.fixture
def client():
    app = create_app()
    repository = InMemoryTaskRepository()
    app.dependency_overrides[get_task_repository] = lambda: repository
    app.dependency_overrides[get_unit_of_work] = InMemoryUnitOfWork
    return TestClient(app)


def test_create_task_returns_201_with_the_task(client):
    response = client.post("/tasks", json={"title": "Learn FastAPI"})

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Learn FastAPI"
    assert body["completed"] is False
    assert "id" in body


def test_create_task_with_empty_title_returns_422(client):
    response = client.post("/tasks", json={"title": "   "})

    assert response.status_code == 422
    assert response.json() == {"detail": "Task title cannot be empty"}


def test_create_task_without_title_returns_422(client):
    response = client.post("/tasks", json={})

    assert response.status_code == 422


def test_list_tasks_returns_created_tasks(client):
    client.post("/tasks", json={"title": "First"})
    client.post("/tasks", json={"title": "Second"})

    response = client.get("/tasks")

    assert response.status_code == 200
    assert sorted(task["title"] for task in response.json()) == ["First", "Second"]


def test_complete_task_returns_the_completed_task(client):
    created = client.post("/tasks", json={"title": "Complete me"}).json()

    response = client.patch(f"/tasks/{created['id']}/complete")

    assert response.status_code == 200
    assert response.json()["completed"] is True


def test_complete_missing_task_returns_404(client):
    response = client.patch(f"/tasks/{uuid4()}/complete")

    assert response.status_code == 404


def test_complete_task_with_invalid_id_returns_422(client):
    response = client.patch("/tasks/not-a-uuid/complete")

    assert response.status_code == 422
