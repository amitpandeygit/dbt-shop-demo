-- Staging: one clean row per order.
-- The loader sometimes sends the same order twice, so we keep only the newest copy of each order.
with source as (
    select * from {{ source('shop', 'orders') }}
),

deduplicated as (
    select *
    from source
    qualify row_number() over (
        partition by order_id
        order by updated_at desc, _loaded_at desc
    ) = 1
)

select
    order_id,
    customer_id,
    order_date,
    lower(status)   as status,
    updated_at,
    _loaded_at
from deduplicated
