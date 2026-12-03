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
    def find_all_by_owner(self, owner_id: UUID) -> list[Task]:
        """Return the tasks owned by one user. Order is not guaranteed.

        There is deliberately no "find all": listing everyone's tasks would be
        an easy way to leak data between users.
        """

    @abstractmethod
    def delete(self, task_id: UUID) -> None: ...
