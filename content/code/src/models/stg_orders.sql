-- One clean row per order line item.
-- Raw is all text; this is where we decide what each column actually means.
with source as (

    select * from raw.orders

),

cleaned as (

    select
        trim(order_id)                     as order_id,
        try_cast(ordered_at as timestamp)  as ordered_at,
        nullif(trim(customer_id), '')      as customer_id,
        upper(trim(sku))                   as sku,
        try_cast(quantity as integer)      as quantity,
        try_cast(unit_price as decimal(10, 2)) as unit_price,
        upper(trim(currency))              as currency,
        lower(trim(channel))               as channel,
        lower(trim(status))                as status,
        dt                                 as export_date,
        _source_file,
        _loaded_at
    from source

),

validated as (

    -- try_cast turns junk into NULL instead of blowing up the query, so we can
    -- drop the bad rows here and count them in the quality step.
    select *
    from cleaned
    where order_id is not null
      and ordered_at is not null
      and sku is not null
      and quantity is not null
      and quantity <> 0
      and unit_price is not null
      and unit_price >= 0
      and currency in ('EUR', 'GBP', 'USD')
      and status in ('paid', 'refunded')

),

deduped as (

    -- The storefront sometimes sends the same line twice. Keep the first copy.
    select
        *,
        row_number() over (
            partition by order_id, sku
            order by ordered_at, export_date, _source_file
        ) as _row_num
    from validated

)

select * exclude (_row_num)
from deduped
where _row_num = 1
