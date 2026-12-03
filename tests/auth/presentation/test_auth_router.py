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

EMAIL = "ada@example.com"
PASSWORD = "correct-horse"


@pytest.fixture
def client():
    app = create_app()
    repository = InMemoryUserRepository()
    app.dependency_overrides[get_user_repository] = lambda: repository
    app.dependency_overrides[get_unit_of_work] = InMemoryUnitOfWork
    app.dependency_overrides[get_password_hasher] = FakePasswordHasher
    app.dependency_overrides[get_token_service] = FakeTokenService
    return TestClient(app)


def _register(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def _login(client, email=EMAIL, password=PASSWORD):
    # OAuth2 password flow sends a form, with the email in the "username" field.
    return client.post("/auth/token", data={"username": email, "password": password})


def test_register_returns_201_without_password_data(client):
    response = _register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == EMAIL
    assert "id" in body
    assert "password" not in body and "password_hash" not in body


def test_register_duplicate_email_returns_409(client):
    _register(client)

    assert _register(client).status_code == 409


def test_register_weak_password_returns_422(client):
    assert _register(client, password="short").status_code == 422


def test_register_invalid_email_returns_422(client):
    assert _register(client, email="not-an-email").status_code == 422


def test_login_returns_bearer_token(client):
    _register(client)

    response = _login(client)

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


@pytest.mark.parametrize(
    ("email", "password"), [(EMAIL, "wrong-password"), ("ghost@example.com", PASSWORD)]
)
def test_login_with_bad_credentials_returns_401_with_same_message(client, email, password):
    _register(client)

    response = _login(client, email=email, password=password)

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_returns_the_authenticated_user(client):
    _register(client)
    token = _login(client).json()["access_token"]

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["email"] == EMAIL


def test_me_without_token_returns_401(client):
    assert client.get("/auth/me").status_code == 401


def test_me_with_invalid_token_returns_401(client):
    response = client.get("/auth/me", headers={"Authorization": "Bearer garbage"})

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
