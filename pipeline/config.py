"""Pipeline configuration, read from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class City:
    name: str
    latitude: float
    longitude: float


CITIES: tuple[City, ...] = (
    City("Tampa", 27.9506, -82.4572),
    City("Miami", 25.7617, -80.1918),
    City("Orlando", 28.5383, -81.3792),
    City("Jacksonville", 30.3322, -81.6557),
    City("Tallahassee", 30.4383, -84.2807),
)

HOURLY_VARIABLES: tuple[str, ...] = (
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
)

API_URL = os.getenv("WEATHER_API_URL", "https://api.open-meteo.com/v1/forecast")
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg2://pipeline:pipeline@localhost:5432/weather"
)
TIMEZONE = os.getenv("PIPELINE_TIMEZONE", "America/New_York")
PAST_DAYS = int(os.getenv("PIPELINE_PAST_DAYS", "2"))
FORECAST_DAYS = int(os.getenv("PIPELINE_FORECAST_DAYS", "1"))
REQUEST_TIMEOUT_SECONDS = int(os.getenv("PIPELINE_REQUEST_TIMEOUT", "20"))
MAX_RETRIES = int(os.getenv("PIPELINE_MAX_RETRIES", "3"))
