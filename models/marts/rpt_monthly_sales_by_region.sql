-- Report: sales per month per region. Orders that earned nothing (cancelled, returned) are left out.
-- The first month comes from a variable, so a job can change it with --vars, without editing SQL.
{{ config(tags=['finance']) }}

select
    cast(date_trunc('month', o.order_date) as date)  as order_month,
    c.region,
    count(*)                                        as orders,
    sum(o.net_revenue)                              as revenue,
    round(sum(o.net_revenue) / count(*), 2)         as avg_order_value
from {{ ref('fct_orders') }} as o
join {{ ref('dim_customers') }} as c on o.customer_id = c.customer_id
where o.net_revenue > 0
  and o.order_date >= cast('{{ var("report_start_date") }}' as date)
group by 1, 2
order by 1, 2
