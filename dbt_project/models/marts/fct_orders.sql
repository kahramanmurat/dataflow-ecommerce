with enriched_orders as (

    select * from {{ ref('int_orders_enriched') }}

),

final as (

    select
        order_id,
        customer_id,
        order_status,
        purchased_at,
        approved_at,
        delivered_carrier_at,
        delivered_customer_at,
        estimated_delivery_at,
        total_order_value,
        total_freight_value,
        total_order_amount,
        item_count,
        total_payment_value,
        primary_payment_type,
        payment_installments,
        review_score,
        delivery_days,
        estimated_vs_actual_days,
        case
            when estimated_vs_actual_days < 0 then true
            else false
        end as is_delivered_late
    from enriched_orders

)

select * from final
