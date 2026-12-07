-- Business-facing mart: net revenue per product category.
with fact as (

    select * from marts.fct_orders

)

select
    coalesce(category, 'unknown')                     as category,
    count(distinct order_id)                          as orders,
    sum(case when not is_refund then quantity else 0 end) as units_sold,
    round(sum(line_amount_eur), 2)                    as net_revenue_eur
from fact
group by 1
order by net_revenue_eur desc
