with enriched_orders as (

    select * from {{ ref('int_orders_enriched') }}

),

daily_revenue as (

    select
        date_trunc('day', purchased_at)::date   as order_date,
        date_trunc('month', purchased_at)::date as order_month,
        count(distinct order_id)                as daily_order_count,
        sum(total_order_amount)                 as daily_revenue,
        sum(total_freight_value)                as daily_freight,
        avg(total_order_amount)                 as daily_avg_order_value
    from enriched_orders
    group by 1, 2

),

with_monthly as (

    select
        order_date,
        order_month,
        daily_order_count,
        daily_revenue,
        daily_freight,
        round(daily_avg_order_value, 2)         as daily_avg_order_value,
        sum(daily_order_count) over (
            partition by order_month
            order by order_date
            rows between unbounded preceding and current row
        )                                       as monthly_order_count,
        sum(daily_revenue) over (
            partition by order_month
            order by order_date
            rows between unbounded preceding and current row
        )                                       as monthly_revenue
    from daily_revenue

)

select * from with_monthly
order by order_date
