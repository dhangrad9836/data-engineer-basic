-- The Day 6 version of mart_daily_revenue.sql.
-- WARNING: this sums EUR, GBP and USD together. That is a real bug, which is
-- exactly why Day 10 exists. Do not ship this one.
with fact as (

    select * from marts.fct_orders

)

select
    order_date,
    count(distinct order_id)                          as orders,
    sum(case when not is_refund then quantity else 0 end) as units_sold,
    round(sum(case when not is_refund then line_amount else 0 end), 2) as gross_revenue,
    round(-sum(case when is_refund then line_amount else 0 end), 2)    as refunds,
    round(sum(line_amount), 2)                        as net_revenue
from fact
group by order_date
order by order_date
