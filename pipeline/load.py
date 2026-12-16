"""Load step: idempotent upsert of clean rows into the database."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import pandas as pd
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    insert,
    update,
)
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

metadata = MetaData()

weather_hourly = Table(
    "weather_hourly",
    metadata,
    Column("city", String(64), primary_key=True),
    Column("observed_at", DateTime, primary_key=True),
    Column("temperature_c", Float, nullable=False),
    Column("humidity_pct", Float, nullable=False),
    Column("precipitation_mm", Float, nullable=False),
    Column("wind_speed_kmh", Float, nullable=False),
    Column("loaded_at", DateTime(timezone=True), nullable=False),
)

pipeline_runs = Table(
    "pipeline_runs",
    metadata,
    Column("run_id", Integer, primary_key=True, autoincrement=True),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Column("status", String(16), nullable=False),
    Column("rows_loaded", Integer, nullable=False, default=0),
    Column("error", String(500)),
)

UPDATABLE = [
    "temperature_c",
    "humidity_pct",
    "precipitation_mm",
    "wind_speed_kmh",
    "loaded_at",
]


def get_engine(url: str) -> Engine:
    return create_engine(url, future=True)


def init_db(engine: Engine) -> None:
    metadata.create_all(engine)


def _upsert_statement(engine: Engine):
    dialect = {"postgresql": postgresql, "sqlite": sqlite}.get(engine.dialect.name)
    if dialect is None:
        raise NotImplementedError(f"Unsupported database: {engine.dialect.name}")
    stmt = dialect.insert(weather_hourly)
    return stmt.on_conflict_do_update(
        index_elements=["city", "observed_at"],
        set_={col: getattr(stmt.excluded, col) for col in UPDATABLE},
    )


def upsert_weather(engine: Engine, df: pd.DataFrame) -> int:
    """Insert new rows and update existing ones. Safe to re-run."""
    if df.empty:
        return 0
    loaded_at = datetime.now(UTC)
    records = [
        {
            **row,
            "observed_at": row["observed_at"].to_pydatetime(),
            "loaded_at": loaded_at,
        }
        for row in df.to_dict(orient="records")
    ]
    with engine.begin() as conn:
        conn.execute(_upsert_statement(engine), records)
    logger.info("Upserted %d rows", len(records))
    return len(records)


def start_run(engine: Engine) -> int:
    with engine.begin() as conn:
        result = conn.execute(
            insert(pipeline_runs).values(started_at=datetime.now(UTC), status="running")
        )
        return result.inserted_primary_key[0]


def finish_run(
    engine: Engine, run_id: int, status: str, rows: int = 0, error: str | None = None
) -> None:
    with engine.begin() as conn:
        conn.execute(
            update(pipeline_runs)
            .where(pipeline_runs.c.run_id == run_id)
            .values(
                finished_at=datetime.now(UTC),
                status=status,
                rows_loaded=rows,
                error=(error or "")[:500] or None,
            )
        )
