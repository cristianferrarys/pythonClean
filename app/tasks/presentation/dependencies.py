"""Composition root for the tasks feature: wires ports to adapters."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.shared.application.unit_of_work import UnitOfWork
from app.shared.infrastructure.database import SessionLocal
from app.shared.infrastructure.sqlalchemy_unit_of_work import SqlAlchemyUnitOfWork
from app.tasks.application.complete_task import CompleteTask
from app.tasks.application.create_task import CreateTask
from app.tasks.application.list_tasks import ListTasks
from app.tasks.domain.task_repository import TaskRepository
from app.tasks.infrastructure.sqlalchemy_task_repository import (
    SqlAlchemyTaskRepository,
)


def get_session() -> Iterator[Session]:
    # One session per request (request scope); closed when the request ends.
    with SessionLocal() as session:
        yield session


def get_task_repository(
    session: Annotated[Session, Depends(get_session)],
) -> TaskRepository:
    # The only place that knows which adapter backs the port.
    return SqlAlchemyTaskRepository(session)


def get_unit_of_work(
    session: Annotated[Session, Depends(get_session)],
) -> UnitOfWork:
    # Same request-scoped session as the repository, so they share a transaction.
    return SqlAlchemyUnitOfWork(session)


RepositoryDep = Annotated[TaskRepository, Depends(get_task_repository)]
UnitOfWorkDep = Annotated[UnitOfWork, Depends(get_unit_of_work)]


def get_create_task(repository: RepositoryDep, unit_of_work: UnitOfWorkDep) -> CreateTask:
    return CreateTask(repository, unit_of_work)


def get_complete_task(
    repository: RepositoryDep, unit_of_work: UnitOfWorkDep
) -> CompleteTask:
    return CompleteTask(repository, unit_of_work)


def get_list_tasks(repository: RepositoryDep) -> ListTasks:
    return ListTasks(repository)
