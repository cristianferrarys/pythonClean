from dataclasses import FrozenInstanceError

import pytest

from app.tasks.domain.task import InvalidTaskTitle, Task
from app.tasks.domain.weather import Weather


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


def test_create_task_without_weather_has_none():
    task = Task.create(title="No weather")

    assert task.weather is None


def test_create_task_stores_weather_snapshot():
    weather = Weather(temperature_celsius=21.5, description="Clear sky")

    task = Task.create(title="Sunny task", weather=weather)

    assert task.weather == weather


def test_weather_is_immutable():
    weather = Weather(temperature_celsius=21.5, description="Clear sky")

    with pytest.raises(FrozenInstanceError):
        weather.temperature_celsius = 30.0


def test_complete_marks_task_as_completed():
    task = Task.create(title="Write tests first")

    task.complete()

    assert task.completed is True
