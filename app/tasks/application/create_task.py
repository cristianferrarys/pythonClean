import logging
from uuid import UUID

from app.shared.application.unit_of_work import UnitOfWork
from app.tasks.domain.task import Task
from app.tasks.domain.task_repository import TaskRepository
from app.tasks.domain.weather import Weather, WeatherProvider, WeatherUnavailable

logger = logging.getLogger(__name__)


class CreateTask:
    def __init__(
        self,
        repository: TaskRepository,
        unit_of_work: UnitOfWork,
        weather_provider: WeatherProvider,
    ) -> None:
        self._repository = repository
        self._unit_of_work = unit_of_work
        self._weather_provider = weather_provider

    def execute(self, title: str, owner_id: UUID) -> Task:
        # External call happens outside the transaction.
        task = Task.create(title=title, owner_id=owner_id, weather=self._current_weather())
        with self._unit_of_work:
            self._repository.save(task)
            self._unit_of_work.commit()
        return task

    def _current_weather(self) -> Weather | None:
        # Business policy: weather is optional, a task is created without it.
        try:
            return self._weather_provider.current()
        except WeatherUnavailable as error:
            logger.warning("Weather unavailable, creating task without it: %s", error)
            return None
