from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.domain.user import User
from app.auth.presentation.dependencies import get_current_user
from app.main import create_app
from app.shared.infrastructure.in_memory_unit_of_work import InMemoryUnitOfWork
from app.tasks.domain.weather import Weather
from app.tasks.infrastructure.fake_weather_provider import FakeWeatherProvider
from app.tasks.infrastructure.in_memory_task_repository import InMemoryTaskRepository
from app.shared.presentation.dependencies import get_unit_of_work
from app.tasks.presentation.dependencies import get_task_repository, get_weather_provider

SUNNY = Weather(temperature_celsius=24.0, description="Clear sky")
AUTHENTICATED_USER = User.register(email="ada@example.com", password_hash="hash")


def _client(weather: Weather | None, authenticated: bool = True) -> TestClient:
    app = create_app()
    repository = InMemoryTaskRepository()
    app.dependency_overrides[get_task_repository] = lambda: repository
    app.dependency_overrides[get_unit_of_work] = InMemoryUnitOfWork
    app.dependency_overrides[get_weather_provider] = lambda: FakeWeatherProvider(weather)
    if authenticated:
        # Like @WithMockUser: skip the token, inject the current user directly.
        app.dependency_overrides[get_current_user] = lambda: AUTHENTICATED_USER
    return TestClient(app)


@pytest.mark.parametrize(
    ("method", "path"),
    [("get", "/tasks"), ("post", "/tasks"), ("patch", f"/tasks/{uuid4()}/complete")],
)
def test_every_task_endpoint_requires_authentication(method, path):
    client = _client(weather=SUNNY, authenticated=False)

    response = client.request(method, path, json={"title": "Sneaky"})

    assert response.status_code == 401


@pytest.fixture
def client():
    return _client(weather=SUNNY)


def test_create_task_returns_201_with_the_task(client):
    response = client.post("/tasks", json={"title": "Learn FastAPI"})

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Learn FastAPI"
    assert body["completed"] is False
    assert body["weather"] == {"temperature_celsius": 24.0, "description": "Clear sky"}
    assert "id" in body


def test_create_task_when_weather_unavailable_returns_201_without_weather():
    client = _client(weather=None)

    response = client.post("/tasks", json={"title": "API is down"})

    assert response.status_code == 201
    assert response.json()["weather"] is None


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
