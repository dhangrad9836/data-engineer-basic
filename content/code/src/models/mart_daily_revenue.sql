-- Business-facing mart: revenue per day, in the reporting currency.
with fact as (

    select * from marts.fct_orders

)

select
    order_date,
    count(distinct order_id)                          as orders,
    sum(case when not is_refund then quantity else 0 end) as units_sold,
    round(sum(case when not is_refund then line_amount_eur else 0 end), 2) as gross_revenue_eur,
    round(-sum(case when is_refund then line_amount_eur else 0 end), 2)     as refunds_eur,
    round(sum(line_amount_eur), 2)                     as net_revenue_eur
from fact
group by order_date
order by order_date
