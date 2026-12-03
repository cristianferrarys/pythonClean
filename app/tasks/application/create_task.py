from app.shared.application.unit_of_work import UnitOfWork
from app.tasks.domain.task import Task
from app.tasks.domain.task_repository import TaskRepository


class CreateTask:
    def __init__(self, repository: TaskRepository, unit_of_work: UnitOfWork) -> None:
        self._repository = repository
        self._unit_of_work = unit_of_work

    def execute(self, title: str) -> Task:
        task = Task.create(title=title)
        with self._unit_of_work:
            self._repository.save(task)
            self._unit_of_work.commit()
        return task
