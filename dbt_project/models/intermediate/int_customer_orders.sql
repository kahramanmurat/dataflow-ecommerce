with customers as (

    select * from {{ ref('stg_customers') }}

),

enriched_orders as (

    select * from {{ ref('int_orders_enriched') }}

),

customer_metrics as (

    select
        c.customer_unique_id,
        count(distinct eo.order_id)           as order_count,
        sum(eo.total_order_amount)            as total_spend,
        avg(eo.total_order_amount)            as avg_order_value,
        min(eo.purchased_at)                  as first_order_at,
        max(eo.purchased_at)                  as last_order_at,
        avg(eo.review_score)                  as avg_review_score
    from customers c
    inner join enriched_orders eo
        on c.customer_id = eo.customer_id
    group by c.customer_unique_id

)

select * from customer_metrics
