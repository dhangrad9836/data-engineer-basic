"""Tests for the transformation and enrichment logic.

These run against an in-memory DuckDB database, so they are fast and need no
warehouse file or network. Run them with:  python -m pytest -q
"""

from pathlib import Path

import duckdb
import pytest

from src import db, enrich

MODELS_DIR = Path(__file__).resolve().parents[1] / "src" / "models"


def order_row(**overrides) -> dict:
    row = {
        "order_id": "ORD-1",
        "ordered_at": "2026-11-01 10:00:00",
        "customer_id": "C1000",
        "sku": "BK-1001",
        "quantity": "1",
        "unit_price": "717.50",
        "currency": "EUR",
        "channel": "web",
        "status": "paid",
        "dt": "2026-11-01",
        "_source_file": "orders_2026-11-01.csv",
    }
    row.update(overrides)
    return row


@pytest.fixture()
def warehouse():
    con = duckdb.connect(":memory:")
    db.ensure_objects(con)
    yield con
    con.close()


def build_staging(con, rows: list[dict]) -> list[tuple]:
    con.executemany(
        """
        insert into raw.orders (
            order_id, ordered_at, customer_id, sku, quantity, unit_price,
            currency, channel, status, dt, _source_file, _loaded_at
        ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, now())
        """,
        [
            (
                r["order_id"], r["ordered_at"], r["customer_id"], r["sku"], r["quantity"],
                r["unit_price"], r["currency"], r["channel"], r["status"], r["dt"], r["_source_file"],
            )
            for r in rows
        ],
    )
    sql = (MODELS_DIR / "stg_orders.sql").read_text(encoding="utf-8")
    con.execute(f"create or replace table staging.stg_orders as {sql}")
    return con.execute("select order_id, sku, quantity from staging.stg_orders order by 1, 2").fetchall()


def test_identical_line_items_are_deduped(warehouse):
    rows = build_staging(warehouse, [order_row(), order_row()])
    assert len(rows) == 1


def test_junk_rows_are_dropped(warehouse):
    rows = build_staging(
        warehouse,
        [
            order_row(order_id="ORD-KEEP"),
            order_row(order_id="ORD-BAD-DATE", ordered_at="not-a-date"),
            order_row(order_id="ORD-ZERO-QTY", quantity="0"),
            order_row(order_id="ORD-BAD-CCY", currency="XYZ"),
        ],
    )
    assert [r[0] for r in rows] == ["ORD-KEEP"]


def test_padded_sku_is_normalised(warehouse):
    rows = build_staging(warehouse, [order_row(sku="  bk-1001  ")])
    assert rows[0][1] == "BK-1001"


def test_refund_keeps_negative_quantity(warehouse):
    rows = build_staging(warehouse, [order_row(order_id="ORD-R", quantity="-2", status="refunded")])
    assert rows[0][2] == -2


def test_fx_rate_is_inverted_to_units_per_eur():
    payload = {"base": "EUR", "date": "2026-12-04", "rates": {"USD": 1.25, "GBP": 0.8}}
    rows = {currency: rate for currency, rate, *_ in enrich.build_rows(payload, fetched_at=None)}
    assert rows["EUR"] == 1.0
    assert rows["USD"] == pytest.approx(0.8)     # 1 USD = 0.80 EUR
    assert rows["GBP"] == pytest.approx(1.25)    # 1 GBP = 1.25 EUR
