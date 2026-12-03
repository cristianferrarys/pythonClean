from __future__ import annotations

from uuid import UUID

from app.tasks.domain.task import Task
from app.tasks.domain.task_repository import TaskRepository


class InMemoryTaskRepository(TaskRepository):
    """Adapter: stores tasks in a dict. Useful for tests and prototyping."""

    def __init__(self) -> None:
        self._tasks: dict[UUID, Task] = {}

    def save(self, task: Task) -> None:
        self._tasks[task.id] = task

    def find_by_id(self, task_id: UUID) -> Task | None:
        return self._tasks.get(task_id)

    def find_all_by_owner(self, owner_id: UUID) -> list[Task]:
        return [task for task in self._tasks.values() if task.is_owned_by(owner_id)]

    def delete(self, task_id: UUID) -> None:
        self._tasks.pop(task_id, None)
