from sqlalchemy import func, select

from pipeline import load, transform


def make_engine():
    engine = load.get_engine("sqlite:///:memory:")
    load.init_db(engine)
    return engine


def count_rows(engine) -> int:
    with engine.connect() as conn:
        return conn.execute(select(func.count()).select_from(load.weather_hourly)).scalar_one()


def test_upsert_inserts_rows(sample_response):
    engine = make_engine()
    df = transform.transform({"Tampa": sample_response})

    assert load.upsert_weather(engine, df) == 3
    assert count_rows(engine) == 3


def test_upsert_is_idempotent_and_updates_values(sample_response):
    engine = make_engine()
    df = transform.transform({"Tampa": sample_response})
    load.upsert_weather(engine, df)

    df.loc[0, "temperature_c"] = 25.0
    load.upsert_weather(engine, df)

    assert count_rows(engine) == 3
    with engine.connect() as conn:
        temps = conn.execute(select(load.weather_hourly.c.temperature_c)).scalars().all()
    assert 25.0 in temps


def test_run_log_records_status():
    engine = make_engine()
    run_id = load.start_run(engine)
    load.finish_run(engine, run_id, "success", rows=42)

    with engine.connect() as conn:
        row = conn.execute(select(load.pipeline_runs)).mappings().one()
    assert row["status"] == "success"
    assert row["rows_loaded"] == 42
    assert row["finished_at"] is not None
