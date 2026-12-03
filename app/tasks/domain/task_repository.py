from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from app.tasks.domain.task import Task


class TaskRepository(ABC):
    """Port: what the domain needs to persist tasks, not how it is done."""

    @abstractmethod
    def save(self, task: Task) -> None: ...

    @abstractmethod
    def find_by_id(self, task_id: UUID) -> Task | None: ...

    @abstractmethod
    def find_all(self) -> list[Task]:
        """Return every task. Order is not guaranteed."""
