with source as (

    select * from {{ source('raw', 'order_items') }}

),

renamed as (

    select
        order_id,
        cast(order_item_id as integer)           as order_item_id,
        product_id,
        seller_id,
        cast(shipping_limit_date as timestamp_ntz) as shipping_limit_date,
        cast(price as numeric(16, 2))            as price,
        cast(freight_value as numeric(16, 2))    as freight_value
    from source

)

select * from renamed
