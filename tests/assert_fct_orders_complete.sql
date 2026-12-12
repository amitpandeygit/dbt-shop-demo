-- A reconciliation test: every order in staging must also be in fct_orders.
-- If an incremental run skips some rows, this test lists them.
select s.order_id, s.order_date, s.updated_at, s._loaded_at
from {{ ref('stg_orders') }} as s
left join {{ ref('fct_orders') }} as f on s.order_id = f.order_id
where f.order_id is null
