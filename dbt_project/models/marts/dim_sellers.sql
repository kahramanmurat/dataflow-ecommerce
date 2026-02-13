with sellers as (

    select * from {{ ref('stg_sellers') }}

),

seller_performance as (

    select * from {{ ref('int_seller_performance') }}

),

final as (

    select
        s.seller_id,
        s.zip_code_prefix,
        s.city,
        s.state,
        coalesce(sp.order_count, 0)                 as order_count,
        coalesce(sp.total_revenue, 0)               as total_revenue,
        round(sp.avg_delivery_days, 1)              as avg_delivery_days,
        round(sp.avg_review_score, 2)               as avg_review_score,
        coalesce(sp.product_count, 0)               as product_count,
        case
            when sp.total_revenue >= (
                    select percentile_cont(0.80) within group (order by total_revenue)
                    from {{ ref('int_seller_performance') }}
                 )
                 and coalesce(sp.avg_review_score, 0) >= 4.0
                then 'Gold'
            when sp.total_revenue >= (
                    select percentile_cont(0.50) within group (order by total_revenue)
                    from {{ ref('int_seller_performance') }}
                 )
                 and coalesce(sp.avg_review_score, 0) >= 3.0
                then 'Silver'
            else 'Bronze'
        end as performance_tier
    from sellers s
    left join seller_performance sp
        on s.seller_id = sp.seller_id

)

select * from final
