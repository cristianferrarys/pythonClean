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
    task = Task.create(title="Persist me")

    repository.save(task)

    assert repository.find_by_id(task.id) == task


def test_save_then_find_keeps_the_weather_snapshot(repository):
    weather = Weather(temperature_celsius=18.5, description="Partly cloudy")
    task = Task.create(title="With weather", weather=weather)

    repository.save(task)

    assert repository.find_by_id(task.id).weather == weather


def test_find_by_id_returns_none_when_missing(repository):
    assert repository.find_by_id(uuid4()) is None


def test_save_existing_task_updates_it(repository):
    task = Task.create(title="Update me")
    repository.save(task)

    task.complete()
    repository.save(task)

    assert repository.find_by_id(task.id).completed is True
    assert len(repository.find_all()) == 1


def test_find_all_returns_every_saved_task(repository):
    first = Task.create(title="First")
    second = Task.create(title="Second")

    repository.save(first)
    repository.save(second)

    assert {task.id for task in repository.find_all()} == {first.id, second.id}
