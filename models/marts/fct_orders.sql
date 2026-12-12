-- Mart: one row per order with its items and payments. Built incrementally with MERGE:
-- the first run builds every order; later runs only read rows that arrived recently, then
-- update the orders that already exist and insert the new ones.
{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='order_id',
    on_schema_change='append_new_columns',
    tags=['finance']
) }}

select
    o.order_id,
    o.customer_id,
    o.order_date,
    o.status,
    i.item_lines,
    i.units,
    i.items_amount,
    p.upi_amount,
    p.card_amount,
    p.cod_amount,
    p.wallet_amount,
    p.total_paid,
    case when o.status in ('cancelled', 'returned') then 0
         else i.items_amount end                        as net_revenue,
    o.updated_at,
    o._loaded_at
from {{ ref('stg_orders') }} as o
left join {{ ref('int_order_items_summed') }} as i on o.order_id = i.order_id
left join {{ ref('int_order_payments_pivoted') }} as p on o.order_id = p.order_id

{% if is_incremental() %}
-- Only on later runs: read the rows the loader delivered in the last few hours.
-- We filter on _loaded_at (when the row reached the warehouse), not updated_at (when it changed
-- in the app), so late-arriving rows are not missed. The lookback window re-reads a little extra;
-- MERGE makes that safe, because an order already in the table is updated, not added twice.
where o._loaded_at > (select max(_loaded_at) from {{ this }}) - interval '{{ var("lookback_hours") }} hours'
{% endif %}
