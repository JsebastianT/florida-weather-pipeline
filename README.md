# Florida Weather Pipeline

![CI](https://github.com/JsebastianT/florida-weather-pipeline/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue)
![PostgreSQL](https://img.shields.io/badge/postgresql-16-blue)
![Docker](https://img.shields.io/badge/docker-compose-blue)
![Daily run](https://github.com/JsebastianT/florida-weather-pipeline/actions/workflows/daily-run.yml/badge.svg)

An end-to-end ETL pipeline that pulls hourly weather data for five Florida cities from the
[Open-Meteo API](https://open-meteo.com/), cleans and validates it with Python, and loads it into
PostgreSQL on a schedule. The whole stack runs with one command through Docker Compose.

**It runs itself:** a GitHub Actions workflow executes the pipeline every morning against a fresh
PostgreSQL service, then publishes the charts and summary below.

## Latest run

<!-- LATEST:START -->
_Last run: December 15, 2026 at 20:23 ET · 360 hourly rows loaded_

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/temperature-dark.png"/>
  <img src="docs/images/temperature-light.png" alt="Hourly temperature in five Florida cities" width="100%"/>
</picture>

**Today (Dec 15)**

| City | Low (°C) | High (°C) | Avg humidity (%) | Rain (mm) |
| --- | ---: | ---: | ---: | ---: |
| Tampa | 15.0 | 20.3 | 95 | 27.4 |
| Miami | 20.1 | 25.3 | 91 | 27.0 |
| Orlando | 13.4 | 20.0 | 94 | 25.5 |
| Jacksonville | 7.8 | 19.5 | 92 | 3.4 |
| Tallahassee | 5.2 | 18.4 | 86 | 15.8 |
<!-- LATEST:END -->

## Architecture

```mermaid
flowchart LR
    A[Open-Meteo API] -->|HTTP + retries| B[Extract<br/>requests]
    B --> C[Transform<br/>pandas<br/>validation + dedup]
    C --> D[Load<br/>SQLAlchemy upsert]
    D --> E[(PostgreSQL<br/>weather_hourly)]
    D --> F[(PostgreSQL<br/>pipeline_runs)]
    E --> G[SQL analytics]
    E --> H[Report<br/>matplotlib charts]
    H --> I[README<br/>updated daily]
```

| Step | What it does |
| --- | --- |
| **Extract** | Calls the API for each city with retries and exponential backoff. |
| **Transform** | Flattens the JSON, types the columns, drops nulls, rejects out-of-range values and removes duplicate keys. |
| **Load** | Upserts rows on `(city, observed_at)`, so re-running never creates duplicates. |
| **Monitor** | Every run is logged in `pipeline_runs` with its status, row count and error message. |
| **Report** | Builds light and dark charts and a daily summary table, and writes them into this README. |
| **Schedule** | GitHub Actions runs the whole flow every day and commits the fresh results. |

## Tech stack

Python 3.12 · pandas · SQLAlchemy 2 · PostgreSQL 16 · matplotlib · Docker Compose · pytest · Ruff · GitHub Actions

## Quick start

```bash
git clone https://github.com/JsebastianT/florida-weather-pipeline.git
cd florida-weather-pipeline
cp .env.example .env
docker compose up -d --build   # starts PostgreSQL and runs the pipeline every hour
docker compose logs -f pipeline
```

Query the data:

```bash
docker compose exec db psql -U pipeline -d weather -f /dev/stdin < sql/analytics.sql
```

Run it once without Docker (needs a running PostgreSQL):

```bash
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg2://pipeline:pipeline@localhost:5432/weather
python -m pipeline.main            # one run
python -m pipeline.main --interval 3600   # every hour
python -m pipeline.report          # rebuild charts and the README summary
```

## Data model

**`weather_hourly`**: one row per city per hour

| Column | Type | Notes |
| --- | --- | --- |
| `city` | text | Primary key (part 1) |
| `observed_at` | timestamp | Primary key (part 2), local time (America/New_York) |
| `temperature_c` | float | °C |
| `humidity_pct` | float | % |
| `precipitation_mm` | float | mm |
| `wind_speed_kmh` | float | km/h |
| `loaded_at` | timestamptz | When the row was last written |

**`pipeline_runs`**: one row per execution (`status`, `rows_loaded`, `error`, timestamps).

## Example analytics

[`sql/analytics.sql`](sql/analytics.sql) includes:

- Daily min/max temperature, average humidity and total rain per city
- Hottest hour of each day per city (`ROW_NUMBER` window function)
- Hour-over-hour temperature change (`LAG`)
- Pipeline health check from the run log

## Tests

```bash
make test   # or: pytest -q
make lint   # ruff check + format check
```

The tests cover extraction (retries and failures with a mocked HTTP session), transformation
(typing, validation, deduplication), loading (idempotent upserts and run logging) and reporting
(chart files and README updates). GitHub Actions runs
lint and tests on every push.

## Project structure

```
pipeline/
  config.py      cities, API and database settings (environment variables)
  extract.py     API client with retries
  transform.py   cleaning and validation with pandas
  load.py        schema, upserts and run log with SQLAlchemy
  main.py        entry point (single run or interval scheduler)
  report.py      charts and README summary with matplotlib
docs/images/     charts published by the daily run
sql/analytics.sql
tests/
Dockerfile
docker-compose.yml
```

## Possible next steps

- Orchestrate with Apache Airflow instead of the interval loop
- Load into a cloud warehouse (BigQuery or Amazon Redshift)
- Add a dashboard on top of the analytics queries

## Author

**Juan Sebastián Torres García**: Data Engineer | Software Engineer
[LinkedIn](https://www.linkedin.com/in/sebastian-torres-data)
