"""Load lake files into the raw schema of the warehouse.

The raw layer is a faithful copy of the lake: every column is text, nothing is
cleaned, nothing is dropped. Two extra columns record provenance.

Re-running is safe: rows from a file we are about to reload are deleted first,
so a file is loaded once no matter how many times the pipeline runs.

Run it with:  python -m src.load
"""

from . import config, db


def lake_glob() -> str:
    """Absolute glob that matches every landed order file, across partitions."""
    return str(config.ORDERS_LAKE_DIR / "*" / "*.csv")


def load_orders(con) -> int:
    # read_csv cannot take its file path as a prepared parameter, so the glob is
    # pasted into the SQL. It comes from config, not from user input.
    glob = lake_glob().replace("'", "''")

    # The incoming view is the lake as it is right now: all_varchar keeps the
    # raw layer text-only, hive_partitioning turns the dt=... folder name into a
    # column, and filename tells us which file each row came from.
    con.execute(
        f"""
        CREATE OR REPLACE TEMP VIEW incoming_orders AS
        SELECT
            order_id, ordered_at, customer_id, sku, quantity, unit_price,
            currency, channel, status, dt,
            regexp_extract(filename, '[^/]+$') AS _source_file
        FROM read_csv(
            '{glob}',
            all_varchar = true,
            hive_partitioning = true,
            filename = true,
            union_by_name = true
        )
        """
    )

    con.execute(
        """
        DELETE FROM raw.orders
        WHERE _source_file IN (SELECT DISTINCT _source_file FROM incoming_orders)
        """
    )
    con.execute(
        """
        INSERT INTO raw.orders (
            order_id, ordered_at, customer_id, sku, quantity, unit_price,
            currency, channel, status, dt, _source_file, _loaded_at
        )
        SELECT
            order_id, ordered_at, customer_id, sku, quantity, unit_price,
            currency, channel, status, dt, _source_file, now()
        FROM incoming_orders
        """
    )

    loaded = con.execute("SELECT count(*) FROM raw.orders").fetchone()[0]
    return int(loaded)


def load_products(con) -> int:
    """Reference data is tiny, so a full replace is the simplest correct thing."""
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


def main() -> None:
    print(run())


if __name__ == "__main__":
    main()
