with products as (

    select * from {{ ref('stg_products') }}

),

category_translation as (

    select * from {{ ref('product_categories_english') }}

),

order_items as (

    select * from {{ ref('stg_order_items') }}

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

product_metrics as (

    select
        oi.product_id,
        count(distinct oi.order_id)             as total_orders,
        sum(oi.price + oi.freight_value)        as total_revenue,
        avg(r.review_score)                     as avg_review_score
    from order_items oi
    left join reviews r
        on oi.order_id = r.order_id
    group by oi.product_id

),

final as (

    select
        p.product_id,
        p.product_category_name,
        ct.product_category_name_english,
        p.product_name_length,
        p.product_description_length,
        p.product_photos_qty,
        p.product_weight_g,
        p.product_length_cm,
        p.product_height_cm,
        p.product_width_cm,
        coalesce(pm.total_orders, 0)            as total_orders,
        coalesce(pm.total_revenue, 0)           as total_revenue,
        round(pm.avg_review_score, 2)           as avg_review_score
    from products p
    left join category_translation ct
        on p.product_category_name = ct.product_category_name
    left join product_metrics pm
        on p.product_id = pm.product_id

)

select * from final
