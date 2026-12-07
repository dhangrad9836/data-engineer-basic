"""Create the source data we are going to pipeline.

This script stands in for the storefront team's nightly export. You would never
own this code in a real job -- it exists so the rest of the project has
something realistic (and deliberately messy) to work with.

Run it with:  python -m src.generate_sources
"""

import csv
import json
import random
from datetime import date, datetime, timedelta

from . import config

SEED = 42          # same seed => same data every time => reproducible tests
DAYS = 30          # how many days of history to create

CATALOG = [
    {"sku": "BK-1001", "product_name": "Bluebird City 3", "category": "city", "unit_cost": "410.00"},
    {"sku": "BK-1002", "product_name": "Bluebird Trail 7", "category": "mountain", "unit_cost": "615.00"},
    {"sku": "BK-1003", "product_name": "Bluebird Gravel RS", "category": "gravel", "unit_cost": "780.00"},
    {"sku": "BK-2001", "product_name": "Featherlight Helmet", "category": "safety", "unit_cost": "38.50"},
    {"sku": "BK-2002", "product_name": "All-Weather Jacket", "category": "apparel", "unit_cost": "52.00"},
    {"sku": "BK-2003", "product_name": "Touring Pannier Pair", "category": "accessories", "unit_cost": "61.25"},
    {"sku": "BK-3001", "product_name": "Chain & Cassette Kit", "category": "spare-parts", "unit_cost": "24.80"},
    {"sku": "BK-3002", "product_name": "Tubeless Tyre 700x40", "category": "spare-parts", "unit_cost": "29.90"},
]

FIELDNAMES = [
    "order_id",
    "ordered_at",
    "customer_id",
    "sku",
    "quantity",
    "unit_price",
    "currency",
    "channel",
    "status",
]

PRICES = {item["sku"]: round(float(item["unit_cost"]) * 1.75, 2) for item in CATALOG}


def build_day(rng: random.Random, day: date) -> list[dict]:
    """One day of orders, the way the storefront would export them."""
    rows: list[dict] = []
    for i in range(rng.randint(18, 34)):
        order_id = f"ORD-{day:%Y%m%d}-{i:04d}"
        ordered_at = datetime.combine(
            day,
            datetime.min.time().replace(
                hour=rng.randint(6, 21), minute=rng.randint(0, 59), second=rng.randint(0, 59)
            ),
        )
        customer_id = f"C{rng.randint(1000, 1119)}"
        channel = rng.choice(["web", "web", "web", "web", "app", "app", "wholesale"])
        currency = rng.choice(["EUR", "EUR", "EUR", "EUR", "EUR", "EUR", "GBP", "USD"])

        for product in rng.sample(CATALOG, k=rng.choice([1, 1, 1, 2, 2, 3])):
            quantity = rng.choice([1, 1, 1, 2, 2, 3])
            status = "refunded" if rng.random() < 0.04 else "paid"
            # A refund is its own order line with a negative quantity.
            ref_suffix = "-R" if status == "refunded" else ""
            if status == "refunded":
                quantity = -quantity

            rows.append(
                {
                    "order_id": f"{order_id}{ref_suffix}",
                    "ordered_at": ordered_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "customer_id": customer_id,
                    "sku": product["sku"],
                    "quantity": str(quantity),
                    "unit_price": f"{PRICES[product['sku']]:.2f}",
                    "currency": currency,
                    "channel": channel,
                    "status": status,
                }
            )
    return rows


def inject_mess(rng: random.Random, rows: list[dict]) -> list[dict]:
    """Make the data look like data from a real system.

    None of this is sabotage: every one of these is a bug you would meet in
    production. You will handle each one in the pipeline, on purpose.
    """
    # 1. A buggy re-send: six line items appear twice in the same file.
    for _ in range(6):
        rows.append(dict(rng.choice(rows)))

    # 2. Some wholesale orders have no customer record yet.
    for row in rng.sample(rows, k=4):
        row["customer_id"] = ""

    # 3. A SKU that is not in the product catalog (a deleted product).
    ghost = dict(rows[rng.randrange(len(rows))])
    ghost.update(
        {
            "order_id": "ORD-GHOST-0001",
            "sku": "BK-9999",
            "quantity": "1",
            "unit_price": "99.00",
            "status": "paid",
        }
    )
    rows.append(ghost)

    # 4. Skus with stray whitespace from a CSV export bug.
    for row in rng.sample(rows, k=5):
        row["sku"] = f" {row['sku']} "

    # 5. Two timestamps the storefront could not format.
    for row in rng.sample(rows, k=2):
        row["ordered_at"] = "not-a-date"

    # 6. A zero-quantity line item (an empty cart that still got exported).
    empty = dict(rows[rng.randrange(len(rows))])
    empty.update({"order_id": "ORD-EMPTY-0001", "quantity": "0", "unit_price": "0.00"})
    rows.append(empty)

    return rows


def main() -> None:
    rng = random.Random(SEED)
    config.RAW_EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    config.REFERENCE_DIR.mkdir(parents=True, exist_ok=True)

    end = date.today() - timedelta(days=1)
    written: list[str] = []

    for offset in range(DAYS - 1, -1, -1):
        day = end - timedelta(days=offset)
        rows = inject_mess(rng, build_day(rng, day))
        path = config.RAW_EXPORTS_DIR / f"orders_{day:%Y-%m-%d}.csv"
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        written.append(path.name)

    # 7. The storefront re-sends one day's file as a "retry" with identical
    #    bytes. Your ingestion must not count it twice.
    retry_day = (end - timedelta(days=12)).strftime("%Y-%m-%d")
    retry_src = config.RAW_EXPORTS_DIR / f"orders_{retry_day}.csv"
    retry_dst = config.RAW_EXPORTS_DIR / f"orders_{retry_day}_retry.csv"
    retry_dst.write_bytes(retry_src.read_bytes())

    # The product catalog: reference data, with one duplicated SKU in the wrong
    # case, because someone re-exported it from two systems.
    catalog = list(CATALOG)
    catalog.append(
        {
            "sku": "bk-1001",
            "product_name": "Bluebird City 3 (old listing)",
            "category": "city",
            "unit_cost": "408.00",
        }
    )
    (config.REFERENCE_DIR / "products.json").write_text(
        json.dumps(catalog, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Wrote {len(written)} order files to {config.RAW_EXPORTS_DIR}")
    print(f"Wrote product catalog to {config.PRODUCTS_PATH}")
    print(f"Date range: {end - timedelta(days=DAYS - 1)} -> {end}")


if __name__ == "__main__":
    main()
