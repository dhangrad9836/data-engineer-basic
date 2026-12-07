-- The product catalog, one row per SKU.
with source as (

    select * from raw.products

),

cleaned as (

    select
        upper(trim(sku))                        as sku,
        trim(product_name)                      as product_name,
        lower(trim(category))                   as category,
        try_cast(unit_cost as decimal(10, 2))   as unit_cost
    from source

)

-- QUALIFY is a DuckDB (and Snowflake/BigQuery) shortcut for filtering on a
-- window function without a subquery. Keeps the newest-looking row per SKU.
select *
from cleaned
qualify row_number() over (partition by sku order by unit_cost desc) = 1
