-- Fact table: one row per order line item, at the grain
-- (order_id, sku). Enriched with the product dimension and FX rates.
with orders as (

    select * from staging.stg_orders

),

products as (

    select * from marts.dim_products

),

fx as (

    select * from raw.fx_rates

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

        -- A refund is a negative quantity, so a plain sum is already net.
        round(o.quantity * o.unit_price, 2) as line_amount,
        o.quantity < 0                      as is_refund,

        fx.rate_to_eur,
        fx.rate_date,

        round(o.quantity * o.unit_price * coalesce(fx.rate_to_eur, 1), 2) as line_amount_eur
    from orders o
    left join products p on o.sku = p.sku
    left join fx on fx.currency = o.currency

)

select * from joined
