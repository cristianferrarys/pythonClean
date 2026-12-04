from uuid import UUID

from app.shared.application.unit_of_work import UnitOfWork
from app.tasks.domain.task import Task, TaskNotFound
from app.tasks.domain.task_repository import TaskRepository


class RenameTask:
    def __init__(self, repository: TaskRepository, unit_of_work: UnitOfWork) -> None:
        self._repository = repository
        self._unit_of_work = unit_of_work

    def execute(self, new_title: str, task_id: UUID, user_id: UUID) -> Task:
        with self._unit_of_work:
            task = self._repository.find_by_id(task_id)
            # Missing and "not yours" look identical on purpose: answering
            # "forbidden" would confirm to an attacker that the id exists.
            if task is None or not task.is_owned_by(user_id):
                raise TaskNotFound(f"Task {task_id} not found")
            task.rename(new_title)
            self._repository.save(task)
            self._unit_of_work.commit()
        return task
