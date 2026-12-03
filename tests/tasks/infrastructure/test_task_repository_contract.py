"""Contract tests: every TaskRepository adapter must pass the same suite."""

from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.shared.infrastructure.database import Base, create_db_engine
from app.tasks.domain.task import Task
from app.tasks.domain.task_repository import TaskRepository
from app.tasks.domain.weather import Weather
from app.tasks.infrastructure.in_memory_task_repository import InMemoryTaskRepository
from app.tasks.infrastructure.sqlalchemy_task_repository import (
    SqlAlchemyTaskRepository,
)

ALICE = uuid4()
BOB = uuid4()


@pytest.fixture(params=["in_memory", "sqlalchemy"])
def repository(request):
    if request.param == "in_memory":
        yield InMemoryTaskRepository()
        return

    engine = create_db_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield SqlAlchemyTaskRepository(session)
    engine.dispose()


def test_is_a_task_repository(repository):
    assert isinstance(repository, TaskRepository)


def test_save_then_find_by_id_returns_the_task(repository):
    task = Task.create(title="Persist me", owner_id=ALICE)

    repository.save(task)

    assert repository.find_by_id(task.id) == task


def test_save_then_find_keeps_owner_and_weather(repository):
    weather = Weather(temperature_celsius=18.5, description="Partly cloudy")
    task = Task.create(title="With weather", owner_id=ALICE, weather=weather)

    repository.save(task)

    found = repository.find_by_id(task.id)
    assert found.owner_id == ALICE
    assert found.weather == weather


def test_find_by_id_returns_none_when_missing(repository):
    assert repository.find_by_id(uuid4()) is None


def test_save_existing_task_updates_it(repository):
    task = Task.create(title="Update me", owner_id=ALICE)
    repository.save(task)

    task.complete()
    repository.save(task)

    assert repository.find_by_id(task.id).completed is True
    assert len(repository.find_all_by_owner(ALICE)) == 1


def test_find_all_by_owner_returns_only_that_owners_tasks(repository):
    first = Task.create(title="Alice 1", owner_id=ALICE)
    second = Task.create(title="Alice 2", owner_id=ALICE)
    bobs = Task.create(title="Bob's", owner_id=BOB)

    for task in (first, second, bobs):
        repository.save(task)

    assert {task.id for task in repository.find_all_by_owner(ALICE)} == {first.id, second.id}
    assert {task.id for task in repository.find_all_by_owner(BOB)} == {bobs.id}


def test_find_all_by_owner_without_tasks_is_empty(repository):
    repository.save(Task.create(title="Alice's", owner_id=ALICE))

    assert repository.find_all_by_owner(uuid4()) == []


def test_deleted_task_is_no_longer_found(repository):
    task = Task.create(title="Delete me", owner_id=ALICE)
    repository.save(task)

    repository.delete(task.id)

    assert repository.find_by_id(task.id) is None
