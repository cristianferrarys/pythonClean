from uuid import uuid4

import pytest

from app.auth.application.authenticate_token import AuthenticateToken
from app.auth.application.login import Login
from app.auth.application.register_user import RegisterUser
from app.auth.domain.password import InvalidCredentials, WeakPassword
from app.auth.domain.token_service import InvalidToken
from app.auth.domain.user import EmailAlreadyRegistered
from app.auth.infrastructure.fake_password_hasher import FakePasswordHasher
from app.auth.infrastructure.fake_token_service import FakeTokenService
from app.auth.infrastructure.in_memory_user_repository import InMemoryUserRepository
from app.shared.infrastructure.in_memory_unit_of_work import InMemoryUnitOfWork

EMAIL = "ada@example.com"
PASSWORD = "correct-horse"


@pytest.fixture
def repository():
    return InMemoryUserRepository()


@pytest.fixture
def hasher():
    return FakePasswordHasher()


@pytest.fixture
def tokens():
    return FakeTokenService()


@pytest.fixture
def register(repository, hasher):
    def _register(email=EMAIL, password=PASSWORD, unit_of_work=None):
        use_case = RegisterUser(repository, hasher, unit_of_work or InMemoryUnitOfWork())
        return use_case.execute(email=email, password=password)

    return _register


# --- RegisterUser ---


def test_register_stores_user_with_hashed_password(repository, register):
    unit_of_work = InMemoryUnitOfWork()

    user = register(unit_of_work=unit_of_work)

    stored = repository.find_by_email(EMAIL)
    assert stored == user
    assert stored.password_hash != PASSWORD
    assert unit_of_work.committed is True


def test_register_rejects_duplicate_email_ignoring_case(register):
    register(email=EMAIL)
    unit_of_work = InMemoryUnitOfWork()

    with pytest.raises(EmailAlreadyRegistered):
        register(email="ADA@example.com", unit_of_work=unit_of_work)

    assert unit_of_work.committed is False


def test_register_rejects_weak_password(repository, register):
    with pytest.raises(WeakPassword):
        register(password="short")

    assert repository.find_by_email(EMAIL) is None


# --- Login ---


def test_login_with_valid_credentials_returns_a_token_for_the_user(
    repository, hasher, tokens, register
):
    user = register()

    token = Login(repository, hasher, tokens).execute(email=EMAIL, password=PASSWORD)

    assert tokens.verify(token) == user.id


def test_login_normalizes_the_email(repository, hasher, tokens, register):
    register()

    token = Login(repository, hasher, tokens).execute(
        email="  ADA@Example.com ", password=PASSWORD
    )

    assert token


def test_login_with_wrong_password_fails(repository, hasher, tokens, register):
    register()

    with pytest.raises(InvalidCredentials):
        Login(repository, hasher, tokens).execute(email=EMAIL, password="wrong-password")


def test_login_with_unknown_email_fails_and_still_checks_a_password(
    repository, hasher, tokens
):
    with pytest.raises(InvalidCredentials):
        Login(repository, hasher, tokens).execute(email="ghost@example.com", password=PASSWORD)

    # Timing-attack protection: a verification ran even without a user.
    assert hasher.verified_hashes == [None]


# --- AuthenticateToken ---


def test_authenticate_valid_token_returns_the_user(repository, tokens, register):
    user = register()

    assert AuthenticateToken(repository, tokens).execute(tokens.issue(user.id)) == user


def test_authenticate_invalid_token_fails(repository, tokens):
    with pytest.raises(InvalidToken):
        AuthenticateToken(repository, tokens).execute("garbage")


def test_authenticate_token_of_unknown_user_fails(repository, tokens):
    with pytest.raises(InvalidToken):
        AuthenticateToken(repository, tokens).execute(tokens.issue(uuid4()))
