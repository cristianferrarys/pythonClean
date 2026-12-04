import logging
from uuid import uuid4

import pytest

from app.shared.infrastructure.in_memory_unit_of_work import InMemoryUnitOfWork
from app.tasks.application.complete_task import CompleteTask
from app.tasks.application.create_task import CreateTask
from app.tasks.application.delete_task import DeleteTask
from app.tasks.application.list_tasks import ListTasks
from app.tasks.application.rename_task import RenameTask
from app.tasks.domain.task import InvalidTaskTitle, Task, TaskNotFound
from app.tasks.domain.weather import Weather
from app.tasks.infrastructure.fake_weather_provider import FakeWeatherProvider
from app.tasks.infrastructure.in_memory_task_repository import InMemoryTaskRepository

ALICE = uuid4()
BOB = uuid4()
SUNNY = Weather(temperature_celsius=24.0, description="Clear sky")


@pytest.fixture
def repository():
    return InMemoryTaskRepository()


@pytest.fixture
def unit_of_work():
    return InMemoryUnitOfWork()


# --- CreateTask ---


def test_create_task_persists_commits_and_returns_the_task(repository, unit_of_work):
    create_task = CreateTask(repository, unit_of_work, FakeWeatherProvider(SUNNY))

    task = create_task.execute(title="Learn use cases", owner_id=ALICE)

    assert task.title == "Learn use cases"
    assert repository.find_by_id(task.id) == task
    assert unit_of_work.committed is True


def test_create_task_belongs_to_the_requesting_user(repository, unit_of_work):
    create_task = CreateTask(repository, unit_of_work, FakeWeatherProvider(SUNNY))

    task = create_task.execute(title="Mine", owner_id=ALICE)

    assert repository.find_by_id(task.id).owner_id == ALICE


def test_create_task_stores_current_weather(repository, unit_of_work):
    create_task = CreateTask(repository, unit_of_work, FakeWeatherProvider(SUNNY))

    task = create_task.execute(title="Sunny task", owner_id=ALICE)

    assert repository.find_by_id(task.id).weather == SUNNY


def test_create_task_without_weather_when_unavailable(repository, unit_of_work, caplog):
    unavailable = FakeWeatherProvider(weather=None)
    create_task = CreateTask(repository, unit_of_work, unavailable)

    with caplog.at_level(logging.WARNING):
        task = create_task.execute(title="Cloudy day for the API", owner_id=ALICE)

    assert repository.find_by_id(task.id).weather is None
    assert unit_of_work.committed is True
    assert "Weather unavailable" in caplog.text


def test_create_task_does_not_persist_nor_commit_invalid_task(repository, unit_of_work):
    create_task = CreateTask(repository, unit_of_work, FakeWeatherProvider(SUNNY))

    with pytest.raises(InvalidTaskTitle):
        create_task.execute(title="  ", owner_id=ALICE)

    assert repository.find_all_by_owner(ALICE) == []
    assert unit_of_work.committed is False


# --- CompleteTask ---


def test_owner_can_complete_their_task(repository, unit_of_work):
    task = Task.create(title="Finish me", owner_id=ALICE)
    repository.save(task)
    complete_task = CompleteTask(repository, unit_of_work)

    completed = complete_task.execute(task_id=task.id, user_id=ALICE)

    assert completed.completed is True
    assert repository.find_by_id(task.id).completed is True
    assert unit_of_work.committed is True


def test_complete_task_raises_and_does_not_commit_when_missing(repository, unit_of_work):
    complete_task = CompleteTask(repository, unit_of_work)

    with pytest.raises(TaskNotFound):
        complete_task.execute(task_id=uuid4(), user_id=ALICE)

    assert unit_of_work.committed is False


def test_other_user_cannot_complete_the_task_and_gets_not_found(repository, unit_of_work):
    task = Task.create(title="Alice's", owner_id=ALICE)
    repository.save(task)
    complete_task = CompleteTask(repository, unit_of_work)

    # Same error as a missing task: Bob must not learn that the task exists.
    with pytest.raises(TaskNotFound):
        complete_task.execute(task_id=task.id, user_id=BOB)

    assert repository.find_by_id(task.id).completed is False
    assert unit_of_work.committed is False


# --- ListTasks ---


def test_list_tasks_returns_only_the_users_tasks(repository):
    first = Task.create(title="First", owner_id=ALICE)
    second = Task.create(title="Second", owner_id=ALICE)
    bobs = Task.create(title="Bob's", owner_id=BOB)
    for task in (first, second, bobs):
        repository.save(task)
    list_tasks = ListTasks(repository)

    assert list_tasks.execute(owner_id=ALICE) == [first, second]
    assert list_tasks.execute(owner_id=BOB) == [bobs]


# --- DeleteTask ---


def test_owner_can_delete_their_task(repository, unit_of_work):
    task = Task.create(title="Delete me", owner_id=ALICE)
    repository.save(task)
    delete_task = DeleteTask(repository, unit_of_work)

    delete_task.execute(task_id=task.id, user_id=ALICE)

    assert repository.find_by_id(task.id) is None
    assert unit_of_work.committed is True


def test_other_user_cannot_delete_the_task_and_gets_not_found(repository, unit_of_work):
    task = Task.create(title="Delete me", owner_id=ALICE)
    repository.save(task)

    delete_task = DeleteTask(repository, unit_of_work)

    with pytest.raises(TaskNotFound):
        delete_task.execute(task_id=task.id, user_id=BOB)

    assert unit_of_work.committed is False
    assert repository.find_by_id(task.id) is not None


def test_delete_task_raises_and_does_not_commit_when_missing(repository, unit_of_work):
    delete_task = DeleteTask(repository, unit_of_work)

    with pytest.raises(TaskNotFound):
        delete_task.execute(task_id=uuid4(), user_id=ALICE)

    assert unit_of_work.committed is False


# --- RenameTask ---


def test_owner_can_rename_their_task(repository, unit_of_work):
    task = Task.create(title="old me", owner_id=ALICE)
    repository.save(task)
    rename_task = RenameTask(repository, unit_of_work)

    rename_task.execute(new_title="New title", task_id=task.id, user_id=ALICE)

    assert repository.find_by_id(task.id).title == "New title"
    assert unit_of_work.committed is True


def test_other_user_cannot_rename_the_task_and_gets_not_found(repository, unit_of_work):
    task = Task.create(title="old title", owner_id=ALICE)
    repository.save(task)
    rename_task = RenameTask(repository, unit_of_work)

    with pytest.raises(TaskNotFound):
        rename_task.execute(new_title="Hacked", task_id=task.id, user_id=BOB)

    assert unit_of_work.committed is False
    assert repository.find_by_id(task.id).title == "old title"


def test_rename_task_raises_and_does_not_commit_when_missing(repository, unit_of_work):
    rename_task = RenameTask(repository, unit_of_work)

    with pytest.raises(TaskNotFound):
        rename_task.execute(new_title="New title", task_id=uuid4(), user_id=ALICE)

    assert unit_of_work.committed is False
