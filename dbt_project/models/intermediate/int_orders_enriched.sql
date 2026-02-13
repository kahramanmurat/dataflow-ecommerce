with orders as (

    select * from {{ ref('stg_orders') }}

),

order_items_agg as (

    select
        order_id,
        sum(price)          as total_order_value,
        sum(freight_value)  as total_freight_value,
        count(*)            as item_count
    from {{ ref('stg_order_items') }}
    group by order_id

),

payments_agg as (

    select
        order_id,
        sum(payment_value)                  as total_payment_value,
        max(payment_installments)           as payment_installments
    from {{ ref('stg_payments') }}
    group by order_id

),

primary_payment as (

    select
        order_id,
        payment_type as primary_payment_type
    from (
        select
            order_id,
            payment_type,
            row_number() over (
                partition by order_id
                order by payment_value desc
            ) as rn
        from {{ ref('stg_payments') }}
    )
    where rn = 1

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

enriched as (

    select
        o.order_id,
        o.customer_id,
        o.order_status,
        o.purchased_at,
        o.approved_at,
        o.delivered_carrier_at,
        o.delivered_customer_at,
        o.estimated_delivery_at,

        coalesce(oi.total_order_value, 0)                     as total_order_value,
        coalesce(oi.total_freight_value, 0)                   as total_freight_value,
        coalesce(oi.total_order_value, 0)
            + coalesce(oi.total_freight_value, 0)             as total_order_amount,
        coalesce(oi.item_count, 0)                            as item_count,

        coalesce(p.total_payment_value, 0)                    as total_payment_value,
        pp.primary_payment_type,
        coalesce(p.payment_installments, 0)                   as payment_installments,

        r.review_score,

        datediff(
            'day',
            o.purchased_at,
            o.delivered_customer_at
        )                                                     as delivery_days,

        datediff(
            'day',
            o.delivered_customer_at,
            o.estimated_delivery_at
        )                                                     as estimated_vs_actual_days

    from orders o
    left join order_items_agg oi on o.order_id = oi.order_id
    left join payments_agg p    on o.order_id = p.order_id
    left join primary_payment pp on o.order_id = pp.order_id
    left join reviews r         on o.order_id = r.order_id

)

select * from enriched
