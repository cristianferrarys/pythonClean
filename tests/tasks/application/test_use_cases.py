from uuid import uuid4

import pytest

from app.shared.infrastructure.in_memory_unit_of_work import InMemoryUnitOfWork
from app.tasks.application.complete_task import CompleteTask
from app.tasks.application.create_task import CreateTask
from app.tasks.application.list_tasks import ListTasks
from app.tasks.domain.task import InvalidTaskTitle, Task, TaskNotFound
from app.tasks.infrastructure.in_memory_task_repository import InMemoryTaskRepository


@pytest.fixture
def repository():
    return InMemoryTaskRepository()


@pytest.fixture
def unit_of_work():
    return InMemoryUnitOfWork()


def test_create_task_persists_commits_and_returns_the_task(repository, unit_of_work):
    create_task = CreateTask(repository, unit_of_work)

    task = create_task.execute(title="Learn use cases")

    assert task.title == "Learn use cases"
    assert repository.find_by_id(task.id) == task
    assert unit_of_work.committed is True


def test_create_task_does_not_persist_nor_commit_invalid_task(repository, unit_of_work):
    create_task = CreateTask(repository, unit_of_work)

    with pytest.raises(InvalidTaskTitle):
        create_task.execute(title="  ")

    assert repository.find_all() == []
    assert unit_of_work.committed is False


def test_complete_task_marks_it_completed_persists_and_commits(repository, unit_of_work):
    task = Task.create(title="Finish me")
    repository.save(task)
    complete_task = CompleteTask(repository, unit_of_work)

    completed = complete_task.execute(task_id=task.id)

    assert completed.completed is True
    assert repository.find_by_id(task.id).completed is True
    assert unit_of_work.committed is True


def test_complete_task_raises_and_does_not_commit_when_missing(repository, unit_of_work):
    complete_task = CompleteTask(repository, unit_of_work)

    with pytest.raises(TaskNotFound):
        complete_task.execute(task_id=uuid4())

    assert unit_of_work.committed is False


def test_list_tasks_returns_all_tasks(repository):
    first = Task.create(title="First")
    second = Task.create(title="Second")
    repository.save(first)
    repository.save(second)
    list_tasks = ListTasks(repository)

    assert list_tasks.execute() == [first, second]
