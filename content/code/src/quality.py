"""Data quality gates.

Every check is a SQL query that returns the rows that BREAK the rule, so zero
rows means pass. A check with severity 'error' fails the whole pipeline; a
check with severity 'warn' is recorded and reported but does not stop the run.

Run it with:  python -m src.quality
"""

from . import db

CHECKS = [
    {
        "name": "stg_orders_line_items_unique",
        "severity": "error",
        "description": "One row per (order_id, sku) in staging",
        "sql": """
            select order_id, sku, count(*) as n
            from staging.stg_orders
            group by 1, 2
            having count(*) > 1
        """,
    },
    {
        "name": "stg_orders_required_fields",
        "severity": "error",
        "description": "No null order_id, ordered_at, sku or quantity",
        "sql": """
            select *
            from staging.stg_orders
            where order_id is null
               or ordered_at is null
               or sku is null
               or quantity is null
        """,
    },
    {
        "name": "stg_orders_currency_accepted",
        "severity": "error",
        "description": "Only currencies we can convert to EUR",
        "sql": """
            select distinct currency
            from staging.stg_orders
            where currency not in ('EUR', 'GBP', 'USD')
        """,
    },
    {
        "name": "fct_orders_product_key_known",
        "severity": "warn",
        "description": "Every line item joins to the product catalog",
        "sql": """
            select order_id, sku
            from marts.fct_orders
            where is_unknown_product
        """,
    },
    {
        "name": "fct_orders_fx_rate_present",
        "severity": "error",
        "description": "Every currency in the fact table has an FX rate",
        "sql": """
            select distinct currency
            from marts.fct_orders
            where rate_to_eur is null
        """,
    },
    {
        "name": "fct_orders_volume_guard",
        "severity": "error",
        "description": "At least 500 line items survived staging",
        "sql": """
            select count(*) as rows
            from marts.fct_orders
            having count(*) < 500
        """,
    },
    {
        "name": "mart_daily_revenue_reconciles",
        "severity": "error",
        "description": "Mart net revenue equals the fact table total",
        "sql": """
            with mart_total as (
                select round(sum(net_revenue_eur), 2) as revenue
                from marts.mart_daily_revenue
            ),
            fact_total as (
                select round(sum(line_amount_eur), 2) as revenue
                from marts.fct_orders
            )
            select mart_total.revenue as mart_revenue, fact_total.revenue as fact_revenue
            from mart_total, fact_total
            where mart_total.revenue <> fact_total.revenue
        """,
    },
    {
        "name": "mart_daily_revenue_fresh",
        "severity": "warn",
        "description": "The newest day in the mart is within 3 days of today",
        "sql": """
            select max(order_date) as newest_day
            from marts.mart_daily_revenue
            having max(order_date) < current_date - interval 3 day
        """,
    },
]


def evaluate(con, check: dict) -> tuple[bool, int]:
    offending = con.execute(check["sql"]).fetchall()
    return len(offending) == 0, len(offending)


def record(con, run_id: str, results: list[dict]) -> None:
    checked_at = db.utcnow()
    con.executemany(
        """
        INSERT INTO meta.dq_results (run_id, check_name, severity, passed, failed_rows, checked_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            (run_id, r["name"], r["severity"], r["passed"], r["failed_rows"], checked_at)
            for r in results
        ],
    )


def run(run_id: str) -> dict:
    con = db.connect()
    try:
        results = []
        for check in CHECKS:
            passed, failed_rows = evaluate(con, check)
            results.append({**check, "passed": passed, "failed_rows": failed_rows})
        record(con, run_id, results)
    finally:
        con.close()

    errors = [r for r in results if not r["passed"] and r["severity"] == "error"]
    warnings = [r for r in results if not r["passed"] and r["severity"] == "warn"]

    for result in results:
        flag = "PASS" if result["passed"] else ("FAIL" if result["severity"] == "error" else "WARN")
        print(f"[{flag}] {result['name']:<32} failed_rows={result['failed_rows']}")

    if errors:
        names = ", ".join(r["name"] for r in errors)
        raise RuntimeError(f"{len(errors)} error-severity check(s) failed: {names}")

    return {"checks": len(results), "errors": 0, "warnings": len(warnings)}


def main() -> None:
    print(run(run_id="manual"))


if __name__ == "__main__":
    main()
