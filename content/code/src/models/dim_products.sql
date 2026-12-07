-- Product dimension: one row per SKU, with a stable integer key.
with products as (

    select * from staging.stg_products

)

select
    row_number() over (order by sku)          as product_key,
    sku,
    product_name,
    coalesce(category, 'unknown')             as category,
    unit_cost
from products
