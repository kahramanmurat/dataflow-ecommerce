{% snapshot snap_orders %}

{{
    config(
        target_database='ECOMMERCE',
        target_schema='SNAPSHOTS',
        unique_key='order_id',
        strategy='check',
        check_cols=['order_status', 'delivered_customer_at'],
        invalidate_hard_deletes=True,
    )
}}

select * from {{ ref('stg_orders') }}

{% endsnapshot %}
