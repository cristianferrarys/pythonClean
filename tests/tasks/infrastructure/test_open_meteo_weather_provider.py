import logging

import httpx
import pytest

from app.tasks.domain.weather import Weather, WeatherProvider, WeatherUnavailable
from app.tasks.infrastructure.open_meteo_weather_provider import (
    OpenMeteoWeatherProvider,
)

SAMPLE_RESPONSE = {
    "current": {"time": "2026-12-03T11:45", "temperature_2m": 10.1, "weather_code": 3}
}


def _provider(handler) -> OpenMeteoWeatherProvider:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OpenMeteoWeatherProvider(client=client, latitude=51.5, longitude=-0.12)


def test_is_a_weather_provider():
    assert isinstance(_provider(lambda request: httpx.Response(200)), WeatherProvider)


def test_translates_api_response_into_domain_weather():
    provider = _provider(lambda request: httpx.Response(200, json=SAMPLE_RESPONSE))

    assert provider.current() == Weather(temperature_celsius=10.1, description="Overcast")


def test_logs_the_fetched_weather(caplog):
    provider = _provider(lambda request: httpx.Response(200, json=SAMPLE_RESPONSE))

    with caplog.at_level(logging.INFO):
        provider.current()

    assert "Weather fetched from Open-Meteo: 10.1°C, Overcast" in caplog.text


def test_sends_coordinates_and_requested_fields():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["params"] = dict(request.url.params)
        return httpx.Response(200, json=SAMPLE_RESPONSE)

    _provider(handler).current()

    assert captured["params"] == {
        "latitude": "51.5",
        "longitude": "-0.12",
        "current": "temperature_2m,weather_code",
    }


def test_unknown_weather_code_still_returns_weather():
    body = {"current": {"temperature_2m": 5.0, "weather_code": 999}}
    provider = _provider(lambda request: httpx.Response(200, json=body))

    assert provider.current().description == "Unknown (code 999)"


def test_server_error_raises_weather_unavailable():
    provider = _provider(lambda request: httpx.Response(500))

    with pytest.raises(WeatherUnavailable):
        provider.current()


def test_timeout_raises_weather_unavailable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    with pytest.raises(WeatherUnavailable):
        _provider(handler).current()


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={"unexpected": "shape"}),
        httpx.Response(200, json={"current": {"temperature_2m": "hot", "weather_code": 1}}),
    ],
)
def test_malformed_response_raises_weather_unavailable(response):
    provider = _provider(lambda request: response)

    with pytest.raises(WeatherUnavailable):
        provider.current()
