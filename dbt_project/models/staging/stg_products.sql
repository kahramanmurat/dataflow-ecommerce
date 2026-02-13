with source as (

    select * from {{ source('raw', 'products') }}

),

renamed as (

    select
        product_id,
        product_category_name,
        coalesce(cast(product_name_length as integer), 0)        as product_name_length,
        coalesce(cast(product_description_length as integer), 0) as product_description_length,
        coalesce(cast(product_photos_qty as integer), 0)         as product_photos_qty,
        coalesce(cast(product_weight_g as numeric(16, 2)), 0)    as product_weight_g,
        coalesce(cast(product_length_cm as numeric(16, 2)), 0)   as product_length_cm,
        coalesce(cast(product_height_cm as numeric(16, 2)), 0)   as product_height_cm,
        coalesce(cast(product_width_cm as numeric(16, 2)), 0)    as product_width_cm
    from source

)

select * from renamed
