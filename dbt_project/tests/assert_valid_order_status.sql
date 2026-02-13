-- Test: Only valid order statuses should exist in fct_orders
select
    order_id,
    order_status
from {{ ref('fct_orders') }}
where order_status not in (
    'created',
    'approved',
    'invoiced',
    'processing',
    'shipped',
    'delivered',
    'unavailable',
    'canceled'
)
