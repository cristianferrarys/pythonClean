"""Contract tests: every UserRepository adapter must pass the same suite."""

from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.auth.domain.user import User
from app.auth.domain.user_repository import UserRepository
from app.auth.infrastructure.in_memory_user_repository import InMemoryUserRepository
from app.auth.infrastructure.sqlalchemy_user_repository import SqlAlchemyUserRepository
from app.shared.infrastructure.database import Base, create_db_engine


@pytest.fixture(params=["in_memory", "sqlalchemy"])
def repository(request):
    if request.param == "in_memory":
        yield InMemoryUserRepository()
        return

    engine = create_db_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield SqlAlchemyUserRepository(session)
    engine.dispose()


def test_is_a_user_repository(repository):
    assert isinstance(repository, UserRepository)


def test_save_then_find_by_id_and_by_email(repository):
    user = User.register(email="ada@example.com", password_hash="hash")

    repository.save(user)

    assert repository.find_by_id(user.id) == user
    assert repository.find_by_email("ada@example.com") == user


def test_unknown_user_returns_none(repository):
    assert repository.find_by_id(uuid4()) is None
    assert repository.find_by_email("ghost@example.com") is None
