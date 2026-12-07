"""Export the marts to docs/data.json, which the dashboard page reads.

GitHub Pages is a static file host, so "serving" a mart means writing it out as
a small JSON file that a bit of browser JavaScript can draw.

Run it with:  python -m src.export
"""

import json
from datetime import datetime, timezone

from . import config, db


def rows_as_dicts(con, sql: str) -> list[dict]:
    cursor = con.execute(sql)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def build_payload(con) -> dict:
    daily = rows_as_dicts(
        con,
        """
        select
            strftime(order_date, '%Y-%m-%d') as date,
            orders,
            units_sold,
            net_revenue_eur
        from marts.mart_daily_revenue
        order by order_date
        """,
    )
    categories = rows_as_dicts(
        con,
        """
        select category, orders, net_revenue_eur
        from marts.mart_category_revenue
        order by net_revenue_eur desc
        """,
    )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reporting_currency": config.REPORTING_CURRENCY,
        "daily": daily,
        "categories": categories,
    }


def run() -> dict:
    con = db.connect(read_only=True)
    try:
        payload = build_payload(con)
    finally:
        con.close()

    docs_dir = config.PROJECT_ROOT / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    target = docs_dir / "data.json"
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    total = round(sum(day["net_revenue_eur"] for day in payload["daily"]), 2)
    return {"days": len(payload["daily"]), "net_revenue_eur": total, "written": str(target.name)}


def main() -> None:
    print(run())


if __name__ == "__main__":
    main()
