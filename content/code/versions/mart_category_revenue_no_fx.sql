-- The Day 6 version of mart_category_revenue.sql.
-- Same caveat as mart_daily_revenue: this adds up EUR, GBP and USD as if they
-- were the same currency. Day 10 fixes it with FX rates.
with fact as (

    select * from marts.fct_orders

)

select
    coalesce(category, 'unknown')                     as category,
    count(distinct order_id)                          as orders,
    sum(case when not is_refund then quantity else 0 end) as units_sold,
    round(sum(line_amount), 2)                        as net_revenue
from fact
group by 1
order by net_revenue desc
