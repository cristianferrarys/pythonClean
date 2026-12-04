from dataclasses import FrozenInstanceError
from uuid import uuid4

import pytest

from app.tasks.domain.task import InvalidTaskTitle, Task
from app.tasks.domain.weather import Weather

OWNER = uuid4()


def test_create_task_starts_not_completed():
    task = Task.create(title="Learn clean architecture", owner_id=OWNER)

    assert task.title == "Learn clean architecture"
    assert task.completed is False
    assert task.id is not None


def test_create_task_strips_title_whitespace():
    task = Task.create(title="  Learn FastAPI  ", owner_id=OWNER)

    assert task.title == "Learn FastAPI"


@pytest.mark.parametrize("title", ["", "   "])
def test_create_task_rejects_empty_title(title):
    with pytest.raises(InvalidTaskTitle):
        Task.create(title=title, owner_id=OWNER)


def test_create_task_records_its_owner():
    task = Task.create(title="Mine", owner_id=OWNER)

    assert task.owner_id == OWNER


def test_is_owned_by_only_its_owner():
    task = Task.create(title="Mine", owner_id=OWNER)

    assert task.is_owned_by(OWNER) is True
    assert task.is_owned_by(uuid4()) is False


def test_create_task_without_weather_has_none():
    task = Task.create(title="No weather", owner_id=OWNER)

    assert task.weather is None


def test_create_task_stores_weather_snapshot():
    weather = Weather(temperature_celsius=21.5, description="Clear sky")

    task = Task.create(title="Sunny task", owner_id=OWNER, weather=weather)

    assert task.weather == weather


def test_weather_is_immutable():
    weather = Weather(temperature_celsius=21.5, description="Clear sky")

    with pytest.raises(FrozenInstanceError):
        weather.temperature_celsius = 30.0


def test_complete_marks_task_as_completed():
    task = Task.create(title="Write tests first", owner_id=OWNER)

    task.complete()

    assert task.completed is True


def test_rename_strips_title_and_keeps_id():
    task = Task.create(title="primer titulo", owner_id=OWNER)
    new_title = "  New  "
    task_id = task.id

    task.rename(new_title)

    assert task.title == "New"
    assert task.id == task_id


@pytest.mark.parametrize("title", ["", "   "])
def test_rename_rejects_empty_title(title):

    task = Task.create(title="primer titulo", owner_id=OWNER)
    task_title = task.title

    with pytest.raises(InvalidTaskTitle):
        task.rename(title)

    assert task.title == task_title
