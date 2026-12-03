from uuid import UUID

from app.shared.application.unit_of_work import UnitOfWork
from app.tasks.domain.task import TaskNotFound
from app.tasks.domain.task_repository import TaskRepository


class DeleteTask:
    def __init__(
        self,
        repository: TaskRepository,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._repository = repository
        self._unit_of_work = unit_of_work

    def execute(self, task_id: UUID, user_id: UUID) -> None:
        with self._unit_of_work:
            task = self._repository.find_by_id(task_id)
            if task is None or not task.is_owned_by(user_id):
                raise TaskNotFound(f"Task {task_id} not found")
            self._repository.delete(task_id)
            self._unit_of_work.commit()
