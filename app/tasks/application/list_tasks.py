from uuid import UUID

from app.tasks.domain.task import Task
from app.tasks.domain.task_repository import TaskRepository


class ListTasks:
    def __init__(self, repository: TaskRepository) -> None:
        self._repository = repository

    def execute(self, owner_id: UUID) -> list[Task]:
        return self._repository.find_all_by_owner(owner_id)
