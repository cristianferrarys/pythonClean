from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel

from app.tasks.domain.task import Task


class CreateTaskRequest(BaseModel):
    title: str


class WeatherResponse(BaseModel):
    temperature_celsius: float
    description: str


class TaskResponse(BaseModel):
    id: UUID
    title: str
    completed: bool
    weather: WeatherResponse | None

    @classmethod
    def from_domain(cls, task: Task) -> TaskResponse:
        weather = task.weather
        return cls(
            id=task.id,
            title=task.title,
            completed=task.completed,
            weather=(
                WeatherResponse(
                    temperature_celsius=weather.temperature_celsius,
                    description=weather.description,
                )
                if weather
                else None
            ),
        )


class RenameTaskRequest(BaseModel):
    title: str
