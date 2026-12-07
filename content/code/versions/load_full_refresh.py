"""The Day 4 version of load.py: full refresh, no incremental logic.

You will replace this with the incremental version on Day 8. Kept here so the
guide can show the journey instead of only the destination.
"""

from . import config, db


def load_orders(con) -> int:
    lake_glob = str(config.ORDERS_LAKE_DIR / "*" / "*.csv").replace("'", "''")
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw.orders AS
        SELECT
            * EXCLUDE (filename, dt),
            cast(dt AS VARCHAR) AS dt,        -- keep the raw layer text-only
            regexp_extract(filename, '[^/]+$') AS _source_file,
            now() AS _loaded_at
        FROM read_csv(
            '{lake_glob}',
            all_varchar = true,
            hive_partitioning = true,
            filename = true,
            union_by_name = true
        )
        """
    )
    return int(con.execute("SELECT count(*) FROM raw.orders").fetchone()[0])


def load_products(con) -> int:
    products_path = str(config.PRODUCTS_PATH).replace("'", "''")
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw.products AS
        SELECT *, now() AS _loaded_at
        FROM read_json_auto('{products_path}')
        """
    )
    return int(con.execute("SELECT count(*) FROM raw.products").fetchone()[0])


def run() -> dict:
    con = db.connect()
    try:
        orders = load_orders(con)
        products = load_products(con)
    finally:
        con.close()
    return {"raw_orders": orders, "raw_products": products}


if __name__ == "__main__":
    print(run())
