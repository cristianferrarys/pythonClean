"""Adapter for the Open-Meteo API (https://open-meteo.com, no API key needed).

Acts as an anti-corruption layer: the API's JSON shape and WMO codes stop
here; only the domain Weather value object goes inward.
"""

import logging
import time

import httpx

from app.tasks.domain.weather import Weather, WeatherProvider, WeatherUnavailable

logger = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# WMO weather interpretation codes, as documented by Open-Meteo.
WMO_DESCRIPTIONS = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


class OpenMeteoWeatherProvider(WeatherProvider):
    def __init__(
        self,
        client: httpx.Client,
        latitude: float,
        longitude: float,
        timeout_seconds: float = 3.0,
    ) -> None:
        self._client = client
        self._latitude = latitude
        self._longitude = longitude
        self._timeout_seconds = timeout_seconds

    def current(self) -> Weather:
        started = time.perf_counter()
        try:
            response = self._client.get(
                FORECAST_URL,
                params={
                    "latitude": self._latitude,
                    "longitude": self._longitude,
                    "current": "temperature_2m,weather_code",
                },
                timeout=self._timeout_seconds,
            )
            response.raise_for_status()
            current = response.json()["current"]
            temperature = float(current["temperature_2m"])
            code = int(current["weather_code"])
        # Only expected failures are translated; real bugs still surface.
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            raise WeatherUnavailable(f"Open-Meteo request failed: {error}") from error

        description = WMO_DESCRIPTIONS.get(code, f"Unknown (code {code})")
        logger.info(
            "Weather fetched from Open-Meteo: %s°C, %s (lat=%s, lon=%s, %.0f ms)",
            temperature,
            description,
            self._latitude,
            self._longitude,
            (time.perf_counter() - started) * 1000,
        )
        return Weather(temperature_celsius=temperature, description=description)
