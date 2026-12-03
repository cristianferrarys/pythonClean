import pytest

from app.tasks.domain.task import InvalidTaskTitle, Task


def test_create_task_starts_not_completed():
    task = Task.create(title="Learn clean architecture")

    assert task.title == "Learn clean architecture"
    assert task.completed is False
    assert task.id is not None


def test_create_task_strips_title_whitespace():
    task = Task.create(title="  Learn FastAPI  ")

    assert task.title == "Learn FastAPI"


@pytest.mark.parametrize("title", ["", "   "])
def test_create_task_rejects_empty_title(title):
    with pytest.raises(InvalidTaskTitle):
        Task.create(title=title)


def test_complete_marks_task_as_completed():
    task = Task.create(title="Write tests first")

    task.complete()

    assert task.completed is True
