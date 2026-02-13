with customers as (

    select * from {{ ref('stg_customers') }}

),

customer_orders as (

    select * from {{ ref('int_customer_orders') }}

),

-- Get the most recent customer record for geographic info
customer_geo as (

    select
        customer_unique_id,
        zip_code_prefix,
        city,
        state,
        row_number() over (
            partition by customer_unique_id
            order by customer_id desc
        ) as rn
    from customers

),

latest_customer_geo as (

    select
        customer_unique_id,
        zip_code_prefix,
        city,
        state
    from customer_geo
    where rn = 1

),

-- Reference date for recency calculation (latest order in the dataset)
reference_date as (

    select max(last_order_at) as max_date
    from customer_orders

),

rfm_scores as (

    select
        co.customer_unique_id,
        lcg.zip_code_prefix,
        lcg.city,
        lcg.state,
        co.order_count,
        co.total_spend,
        round(co.avg_order_value, 2)                        as avg_order_value,
        co.first_order_at,
        co.last_order_at,
        round(co.avg_review_score, 2)                       as avg_review_score,
        datediff('day', co.last_order_at, rd.max_date)      as recency_days,

        ntile(5) over (order by datediff('day', co.last_order_at, rd.max_date) asc)
            as rfm_recency_score,
        ntile(5) over (order by co.order_count asc)
            as rfm_frequency_score,
        ntile(5) over (order by co.total_spend asc)
            as rfm_monetary_score

    from customer_orders co
    inner join latest_customer_geo lcg
        on co.customer_unique_id = lcg.customer_unique_id
    cross join reference_date rd

),

segmented as (

    select
        *,
        case
            when rfm_recency_score >= 4 and rfm_frequency_score >= 4 and rfm_monetary_score >= 4
                then 'Champions'
            when rfm_frequency_score >= 3 and rfm_monetary_score >= 3
                then 'Loyal Customers'
            when rfm_recency_score >= 4 and rfm_frequency_score <= 2
                then 'Potential Loyalists'
            when rfm_recency_score <= 2 and rfm_frequency_score >= 3
                then 'At Risk'
            when rfm_recency_score <= 2 and rfm_frequency_score <= 2 and rfm_monetary_score <= 2
                then 'Lost'
            else 'Hibernating'
        end as rfm_segment
    from rfm_scores

)

select * from segmented
