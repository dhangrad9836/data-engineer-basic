"""One place that knows how to talk to the warehouse."""

from datetime import datetime, timezone

import duckdb

from . import config


def utcnow() -> datetime:
    """Naive UTC timestamp, which is what our TIMESTAMP columns store."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open the DuckDB warehouse, creating the file and schemas if needed."""
    config.WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.WAREHOUSE_PATH), read_only=read_only)
    if not read_only:
        ensure_objects(con)
    return con


def ensure_objects(con: duckdb.DuckDBPyConnection) -> None:
    """Create schemas and the small bookkeeping tables. Safe to run every time."""
    for schema in ("raw", "staging", "marts", "meta"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    # Raw layer: everything is text, exactly as it landed. Typing happens in staging.
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS raw.orders (
            order_id     VARCHAR,
            ordered_at   VARCHAR,
            customer_id  VARCHAR,
            sku          VARCHAR,
            quantity     VARCHAR,
            unit_price   VARCHAR,
            currency     VARCHAR,
            channel      VARCHAR,
            status       VARCHAR,
            dt           VARCHAR,   -- hive partition: the day the export was dropped
            _source_file VARCHAR,   -- which lake file this row came from
            _loaded_at   TIMESTAMP
        )
        """
    )

    con.execute(
        """
        CREATE TABLE IF NOT EXISTS raw.fx_rates (
            currency    VARCHAR,
            rate_to_eur DOUBLE,
            rate_date   DATE,
            fetched_at  TIMESTAMP
        )
        """
    )

    con.execute(
        """
        CREATE TABLE IF NOT EXISTS meta.pipeline_runs (
            run_id      VARCHAR,
            step        VARCHAR,
            status      VARCHAR,
            started_at  TIMESTAMP,
            finished_at TIMESTAMP,
            details     VARCHAR,
            error       VARCHAR
        )
        """
    )

    con.execute(
        """
        CREATE TABLE IF NOT EXISTS meta.dq_results (
            run_id      VARCHAR,
            check_name  VARCHAR,
            severity    VARCHAR,
            passed      BOOLEAN,
            failed_rows BIGINT,
            checked_at  TIMESTAMP
        )
        """
    )
