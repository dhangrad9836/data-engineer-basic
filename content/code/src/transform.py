"""Run the SQL models that turn raw text into a small star schema.

Each model is a .sql file in src/models/ that produces one table. The MODELS
list is the dependency order -- a model may only use tables built above it.

Run it with:  python -m src.transform
"""

from pathlib import Path

from . import db

MODELS_DIR = Path(__file__).resolve().parent / "models"

# (schema, model name) in the order they must run.
MODELS = [
    ("staging", "stg_orders"),
    ("staging", "stg_products"),
    ("marts", "dim_products"),
    ("marts", "fct_orders"),
    ("marts", "mart_daily_revenue"),
    ("marts", "mart_category_revenue"),
]


def run_model(con, schema: str, name: str) -> int:
    sql = (MODELS_DIR / f"{name}.sql").read_text(encoding="utf-8")
    con.execute(f"CREATE OR REPLACE TABLE {schema}.{name} AS {sql}")
    return int(con.execute(f"SELECT count(*) FROM {schema}.{name}").fetchone()[0])


def run() -> dict:
    con = db.connect()
    counts: dict[str, int] = {}
    try:
        for schema, name in MODELS:
            counts[f"{schema}.{name}"] = run_model(con, schema, name)
    finally:
        con.close()
    return counts


def main() -> None:
    for model, rows in run().items():
        print(f"{model:<32} {rows:>7} rows")


if __name__ == "__main__":
    main()
