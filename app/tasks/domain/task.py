from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

from app.tasks.domain.weather import Weather


class InvalidTaskTitle(ValueError):
    """Raised when a task title breaks the domain rules."""


class TaskNotFound(LookupError):
    """Raised when a task does not exist or the user is not allowed to see it."""


def _clean_title(title: str) -> str:
    clean_title = title.strip()
    if not clean_title:
        raise InvalidTaskTitle("Task title cannot be empty")
    return clean_title


@dataclass
class Task:
    id: UUID
    title: str
    # Just an id: the tasks feature does not depend on the auth feature's User.
    owner_id: UUID
    completed: bool = False
    weather: Weather | None = None

    @classmethod
    def create(cls, title: str, owner_id: UUID, weather: Weather | None = None) -> Task:
        clean_title = _clean_title(title)
        return cls(id=uuid4(), title=clean_title, owner_id=owner_id, weather=weather)

    def is_owned_by(self, user_id: UUID) -> bool:
        return self.owner_id == user_id

    def complete(self) -> None:
        self.completed = True

    def rename(self, new_title: str) -> None:
        self.title = _clean_title(new_title)
