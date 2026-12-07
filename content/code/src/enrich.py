"""Refresh exchange rates from a public API, with retries and a cache fallback.

An API in the middle of a pipeline is a new kind of failure: it can be slow,
rate-limited, or down. So: short timeout, a couple of retries, and if it still
fails, fall back to the last payload we cached instead of killing the run.

Run it with:  python -m src.enrich
"""

import json
import time
from datetime import date

import requests

from . import config, db

SYMBOLS = ["USD", "GBP"]        # everything we bill in, other than EUR
TIMEOUT_SECONDS = 10
MAX_ATTEMPTS = 3


def fetch_rates() -> dict:
    """Ask the rates API for today's EUR -> USD/GBP rates."""
    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.get(
                config.FX_URL,
                params={"base": config.REPORTING_CURRENCY, "symbols": ",".join(SYMBOLS)},
                timeout=TIMEOUT_SECONDS,
                headers={"User-Agent": "bluebird-bikes-pipeline/1.0"},
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("base") != config.REPORTING_CURRENCY or not payload.get("rates"):
                raise ValueError(f"unexpected payload: {payload}")
            return payload
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            if attempt < MAX_ATTEMPTS:
                time.sleep(attempt)          # 1s, then 2s
    raise RuntimeError(f"rates API failed after {MAX_ATTEMPTS} attempts: {last_error}")


def cache_path(rate_date: str):
    config.FX_LAKE_DIR.mkdir(parents=True, exist_ok=True)
    return config.FX_LAKE_DIR / f"rates_{rate_date}.json"


def write_cache(payload: dict) -> None:
    path = cache_path(payload["date"])
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (config.FX_LAKE_DIR / "latest_rates.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )


def read_cache() -> dict:
    """Most recent cached payload, newest file first."""
    candidates = sorted(config.FX_LAKE_DIR.glob("rates_*.json"), reverse=True)
    if not candidates:
        raise FileNotFoundError(
            "No rates API response and no cached rates. Run again when the API is reachable."
        )
    return json.loads(candidates[0].read_text(encoding="utf-8"))


def build_rows(payload: dict, fetched_at) -> list[tuple]:
    """Turn an API payload into (currency, rate_to_eur, rate_date, fetched_at).

    The API gives units of foreign currency per 1 EUR (USD = 1.08 means one euro
    buys 1.08 dollars), so the multiplier we need is its reciprocal.
    """
    rows = [(config.REPORTING_CURRENCY, 1.0, date.fromisoformat(payload["date"]), fetched_at)]
    for symbol, rate in payload["rates"].items():
        rows.append((symbol, round(1.0 / float(rate), 6), date.fromisoformat(payload["date"]), fetched_at))
    return rows


def run() -> dict:
    source = "api"
    try:
        payload = fetch_rates()
        write_cache(payload)
    except Exception:
        payload = read_cache()
        source = "cache"

    fetched_at = db.utcnow()
    rows = build_rows(payload, fetched_at)

    con = db.connect()
    try:
        con.execute("DELETE FROM raw.fx_rates")
        con.executemany(
            "INSERT INTO raw.fx_rates (currency, rate_to_eur, rate_date, fetched_at) VALUES (?, ?, ?, ?)",
            rows,
        )
    finally:
        con.close()

    return {"source": source, "currencies": len(rows), "rate_date": payload["date"]}


def main() -> None:
    print(run())


if __name__ == "__main__":
    main()
