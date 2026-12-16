"""Extract step: download hourly weather data from the Open-Meteo API."""

from __future__ import annotations

import logging
import time
from typing import Any

import requests

from pipeline import config
from pipeline.config import City

logger = logging.getLogger(__name__)


class ExtractError(RuntimeError):
    """Raised when the API cannot be reached after all retries."""


def build_params(city: City) -> dict[str, Any]:
    return {
        "latitude": city.latitude,
        "longitude": city.longitude,
        "hourly": ",".join(config.HOURLY_VARIABLES),
        "timezone": config.TIMEZONE,
        "past_days": config.PAST_DAYS,
        "forecast_days": config.FORECAST_DAYS,
    }


def fetch_city(city: City, session: requests.Session | None = None) -> dict[str, Any]:
    """Fetch raw JSON for one city, retrying with exponential backoff."""
    http = session or requests.Session()
    last_error: Exception | None = None

    for attempt in range(1, config.MAX_RETRIES + 1):
        try:
            response = http.get(
                config.API_URL,
                params=build_params(city),
                timeout=config.REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            logger.info("Fetched %s (attempt %d)", city.name, attempt)
            return response.json()
        except requests.RequestException as exc:
            last_error = exc
            wait = 2 ** (attempt - 1)
            logger.warning("Fetch failed for %s (attempt %d): %s", city.name, attempt, exc)
            if attempt < config.MAX_RETRIES:
                time.sleep(wait)

    raise ExtractError(f"Could not fetch data for {city.name}") from last_error


def fetch_all(cities: tuple[City, ...] = config.CITIES) -> dict[str, dict[str, Any]]:
    """Fetch every configured city. Returns {city_name: raw_json}."""
    with requests.Session() as session:
        return {city.name: fetch_city(city, session) for city in cities}
