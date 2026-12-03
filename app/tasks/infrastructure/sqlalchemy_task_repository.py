from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.tasks.domain.task import Task
from app.tasks.domain.task_repository import TaskRepository
from app.tasks.domain.weather import Weather
from app.tasks.infrastructure.task_model import TaskModel


class SqlAlchemyTaskRepository(TaskRepository):
    """Adapter: persists tasks with SQLAlchemy, mapping ORM <-> domain."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, task: Task) -> None:
        # No commit here: the UnitOfWork owns the transaction.
        self._session.merge(_to_model(task))

    def find_by_id(self, task_id: UUID) -> Task | None:
        model = self._session.get(TaskModel, task_id)
        return _to_domain(model) if model else None

    def find_all_by_owner(self, owner_id: UUID) -> list[Task]:
        # Filtering happens in SQL (WHERE owner_id = ?), not in Python.
        models = self._session.scalars(
            select(TaskModel).where(TaskModel.owner_id == owner_id)
        ).all()
        return [_to_domain(model) for model in models]

    def delete(self, task_id: UUID) -> None:
        model = self._session.get(TaskModel, task_id)
        if model is None:
            return  # nothing to delete: idempotent, like the in-memory adapter
        self._session.delete(model)
        # Send the DELETE now (still inside the transaction, NOT a commit), so the
        # identity map forgets the object and find_by_id returns None.
        self._session.flush()


def _to_model(task: Task) -> TaskModel:
    weather = task.weather
    return TaskModel(
        id=task.id,
        title=task.title,
        owner_id=task.owner_id,
        completed=task.completed,
        weather_temperature_celsius=weather.temperature_celsius if weather else None,
        weather_description=weather.description if weather else None,
    )


def _to_domain(model: TaskModel) -> Task:
    return Task(
        id=model.id,
        title=model.title,
        owner_id=model.owner_id,
        completed=model.completed,
        weather=_weather_to_domain(model),
    )


def _weather_to_domain(model: TaskModel) -> Weather | None:
    if model.weather_temperature_celsius is None or model.weather_description is None:
        return None
    return Weather(
        temperature_celsius=model.weather_temperature_celsius,
        description=model.weather_description,
    )
