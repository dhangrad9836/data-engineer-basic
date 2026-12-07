"""Every path and constant the pipeline needs, in one place."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"
RAW_EXPORTS_DIR = DATA_DIR / "raw_exports"      # where the storefront drops CSVs
REFERENCE_DIR = DATA_DIR / "reference"          # small reference data (product catalog)
LAKE_DIR = DATA_DIR / "lake"                    # our landing zone (immutable copies)
WAREHOUSE_DIR = DATA_DIR / "warehouse"          # the DuckDB database file

PRODUCTS_PATH = REFERENCE_DIR / "products.json"
ORDERS_LAKE_DIR = LAKE_DIR / "orders"
FX_LAKE_DIR = LAKE_DIR / "fx"
ORDER_MANIFEST_PATH = LAKE_DIR / "orders_manifest.json"
WAREHOUSE_PATH = WAREHOUSE_DIR / "bikes.duckdb"

# The shop bills in three currencies. EUR is the reporting currency.
CURRENCIES = ("EUR", "GBP", "USD")
REPORTING_CURRENCY = "EUR"

FX_URL = "https://api.frankfurter.dev/v1/latest"
