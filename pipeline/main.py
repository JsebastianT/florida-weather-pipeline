"""Entry point: run the ETL once, or on a fixed interval."""

from __future__ import annotations

import argparse
import logging
import time

from pipeline import config, extract, load, transform

logger = logging.getLogger("pipeline")


def run_once(database_url: str = config.DATABASE_URL) -> int:
    """Run extract -> transform -> load one time. Returns rows loaded."""
    engine = load.get_engine(database_url)
    load.init_db(engine)
    run_id = load.start_run(engine)
    try:
        raw = extract.fetch_all()
        clean = transform.transform(raw)
        rows = load.upsert_weather(engine, clean)
    except Exception as exc:
        load.finish_run(engine, run_id, "failed", error=str(exc))
        logger.exception("Run %d failed", run_id)
        raise
    load.finish_run(engine, run_id, "success", rows=rows)
    logger.info("Run %d finished: %d rows", run_id, rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Florida weather ETL pipeline")
    parser.add_argument(
        "--interval",
        type=int,
        default=0,
        help="Seconds between runs. 0 (default) runs once and exits.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    if args.interval <= 0:
        run_once()
        return

    while True:
        try:
            run_once()
        except Exception:  # noqa: BLE001 - keep the scheduler alive
            logger.warning("Run failed; next attempt in %d seconds", args.interval)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
