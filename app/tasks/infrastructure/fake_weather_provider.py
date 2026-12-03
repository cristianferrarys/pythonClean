from app.tasks.domain.weather import Weather, WeatherProvider, WeatherUnavailable


class FakeWeatherProvider(WeatherProvider):
    """Adapter for tests/prototyping: fixed weather, or unavailable if None."""

    def __init__(self, weather: Weather | None) -> None:
        self._weather = weather

    def current(self) -> Weather:
        if self._weather is None:
            raise WeatherUnavailable("Fake weather provider is unavailable")
        return self._weather
