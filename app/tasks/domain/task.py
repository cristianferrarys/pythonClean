from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

from app.tasks.domain.weather import Weather


class InvalidTaskTitle(ValueError):
    """Raised when a task title breaks the domain rules."""


class TaskNotFound(LookupError):
    """Raised when a task with the given id does not exist."""


@dataclass
class Task:
    id: UUID
    title: str
    completed: bool = False
    weather: Weather | None = None

    @classmethod
    def create(cls, title: str, weather: Weather | None = None) -> Task:
        clean_title = title.strip()
        if not clean_title:
            raise InvalidTaskTitle("Task title cannot be empty")
        return cls(id=uuid4(), title=clean_title, weather=weather)

    def complete(self) -> None:
        self.completed = True
