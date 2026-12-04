"""Composition root for the tasks feature: wires ports to adapters."""

from collections.abc import Iterator
from typing import Annotated

import httpx
from fastapi import Depends

from app.shared.infrastructure.settings import get_settings
from app.shared.presentation.dependencies import SessionDep, UnitOfWorkDep
from app.tasks.application.complete_task import CompleteTask
from app.tasks.application.create_task import CreateTask
from app.tasks.application.delete_task import DeleteTask
from app.tasks.application.list_tasks import ListTasks
from app.tasks.application.rename_task import RenameTask
from app.tasks.domain.task_repository import TaskRepository
from app.tasks.domain.weather import WeatherProvider
from app.tasks.infrastructure.open_meteo_weather_provider import (
    OpenMeteoWeatherProvider,
)
from app.tasks.infrastructure.sqlalchemy_task_repository import (
    SqlAlchemyTaskRepository,
)


def get_task_repository(session: SessionDep) -> TaskRepository:
    # The only place that knows which adapter backs the port.
    return SqlAlchemyTaskRepository(session)


def get_http_client() -> Iterator[httpx.Client]:
    # One HTTP client per request; closed when the request ends.
    with httpx.Client() as client:
        yield client


def get_weather_provider(
    client: Annotated[httpx.Client, Depends(get_http_client)],
) -> WeatherProvider:
    settings = get_settings()
    return OpenMeteoWeatherProvider(
        client=client,
        latitude=settings.weather_latitude,
        longitude=settings.weather_longitude,
        timeout_seconds=settings.weather_timeout_seconds,
    )


RepositoryDep = Annotated[TaskRepository, Depends(get_task_repository)]
WeatherProviderDep = Annotated[WeatherProvider, Depends(get_weather_provider)]


def get_create_task(
    repository: RepositoryDep,
    unit_of_work: UnitOfWorkDep,
    weather_provider: WeatherProviderDep,
) -> CreateTask:
    return CreateTask(repository, unit_of_work, weather_provider)


def get_complete_task(repository: RepositoryDep, unit_of_work: UnitOfWorkDep) -> CompleteTask:
    return CompleteTask(repository, unit_of_work)


def get_list_tasks(repository: RepositoryDep) -> ListTasks:
    return ListTasks(repository)


def get_delete_task(repository: RepositoryDep, unit_of_work: UnitOfWorkDep) -> DeleteTask:
    return DeleteTask(repository, unit_of_work)


def get_rename_task(
    repository: RepositoryDep,
    unit_of_work: UnitOfWorkDep,
) -> RenameTask:
    return RenameTask(repository, unit_of_work)
