-- The Day 6 version of fct_orders.sql, before FX rates exist.
-- Revenue is still in mixed currencies here; Day 10 adds the FX join.
with orders as (

    select * from staging.stg_orders

),

products as (

    select * from marts.dim_products

),

joined as (

    select
        o.order_id,
        o.sku,
        o.ordered_at,
        cast(o.ordered_at as date)          as order_date,
        o.customer_id,
        o.channel,
        o.status,
        o.quantity,
        o.unit_price,
        o.currency,
        o.export_date,

        p.product_key,
        p.product_name,
        p.category,
        p.unit_cost,
        p.product_key is null               as is_unknown_product,

        round(o.quantity * o.unit_price, 2) as line_amount,
        o.quantity < 0                      as is_refund
    from orders o
    left join products p on o.sku = p.sku

)

select * from joined
