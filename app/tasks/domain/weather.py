from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


class WeatherUnavailable(Exception):
    """Raised when the current weather cannot be obtained right now."""


@dataclass(frozen=True)
class Weather:
    """Value object: a snapshot of the weather at a given moment."""

    temperature_celsius: float
    description: str


class WeatherProvider(ABC):
    """Port: where the current weather comes from is an infrastructure detail."""

    @abstractmethod
    def current(self) -> Weather:
        """Return the current weather or raise WeatherUnavailable."""
