-- Mart: one row per customer, with region (from the seed) and order totals.
-- This model has an enforced contract (see _marts.yml): dbt checks the column names and types
-- before it replaces the table, so a change here cannot silently break the people who read it.
with order_totals as (
    select
        customer_id,
        min(order_date)    as first_order_date,
        max(order_date)    as last_order_date,
        count(*)           as number_of_orders,
        sum(net_revenue)   as lifetime_value
    from {{ ref('fct_orders') }}
    group by customer_id
)

select
    c.customer_id,
    c.customer_name,
    c.email,
    r.city_name,
    r.state,
    r.region,
    c.signup_date,
    t.first_order_date,
    t.last_order_date,
    coalesce(t.number_of_orders, 0)                              as number_of_orders,
    cast(coalesce(t.lifetime_value, 0) as decimal(12, 2))        as lifetime_value
from {{ ref('stg_customers') }} as c
left join {{ ref('city_region') }} as r on c.city = r.city
left join order_totals as t on c.customer_id = t.customer_id
