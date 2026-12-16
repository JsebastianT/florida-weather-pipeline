"""Transform step: flatten raw API responses into clean, validated rows."""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

COLUMN_MAP = {
    "time": "observed_at",
    "temperature_2m": "temperature_c",
    "relative_humidity_2m": "humidity_pct",
    "precipitation": "precipitation_mm",
    "wind_speed_10m": "wind_speed_kmh",
}

# Physically plausible ranges for Florida. Rows outside them are rejected.
VALID_RANGES = {
    "temperature_c": (-15.0, 50.0),
    "humidity_pct": (0.0, 100.0),
    "precipitation_mm": (0.0, 300.0),
    "wind_speed_kmh": (0.0, 400.0),
}

OUTPUT_COLUMNS = ["city", *COLUMN_MAP.values()]


def to_frame(city: str, raw: dict[str, Any]) -> pd.DataFrame:
    """Turn one city's raw JSON into a DataFrame with typed columns."""
    hourly = raw.get("hourly")
    if not hourly or "time" not in hourly:
        raise ValueError(f"Response for {city} has no hourly data")

    df = pd.DataFrame({src: hourly.get(src) for src in COLUMN_MAP}).rename(columns=COLUMN_MAP)
    df.insert(0, "city", city)
    df["observed_at"] = pd.to_datetime(df["observed_at"])
    for column in VALID_RANGES:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    return df


def validate(df: pd.DataFrame) -> pd.DataFrame:
    """Drop rows with missing or out-of-range values and duplicate keys."""
    before = len(df)
    df = df.dropna(subset=OUTPUT_COLUMNS)
    for column, (low, high) in VALID_RANGES.items():
        df = df[df[column].between(low, high)]
    df = df.drop_duplicates(subset=["city", "observed_at"], keep="last")

    dropped = before - len(df)
    if dropped:
        logger.warning("Dropped %d invalid rows", dropped)
    return df.reset_index(drop=True)


def transform(raw_by_city: dict[str, dict[str, Any]]) -> pd.DataFrame:
    """Build one validated DataFrame from all cities."""
    frames = [to_frame(city, raw) for city, raw in raw_by_city.items()]
    if not frames:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)
    combined = pd.concat(frames, ignore_index=True)
    return validate(combined)[OUTPUT_COLUMNS]
