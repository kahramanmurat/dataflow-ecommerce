with order_items as (

    select * from {{ ref('stg_order_items') }}

),

orders as (

    select * from {{ ref('stg_orders') }}

),

reviews as (

    select
        order_id,
        review_score
    from (
        select
            order_id,
            review_score,
            row_number() over (
                partition by order_id
                order by review_answered_at desc nulls last
            ) as rn
        from {{ ref('stg_reviews') }}
    )
    where rn = 1

),

seller_metrics as (

    select
        oi.seller_id,
        count(distinct oi.order_id)                         as order_count,
        sum(oi.price + oi.freight_value)                    as total_revenue,
        avg(
            datediff('day', o.purchased_at, o.delivered_customer_at)
        )                                                   as avg_delivery_days,
        avg(r.review_score)                                 as avg_review_score,
        count(distinct oi.product_id)                       as product_count
    from order_items oi
    inner join orders o
        on oi.order_id = o.order_id
    left join reviews r
        on oi.order_id = r.order_id
    group by oi.seller_id

)

select * from seller_metrics
