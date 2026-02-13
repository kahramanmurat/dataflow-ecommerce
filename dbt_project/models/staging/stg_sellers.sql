with source as (

    select * from {{ source('raw', 'sellers') }}

),

renamed as (

    select
        seller_id,
        seller_zip_code_prefix                  as zip_code_prefix,
        upper(trim(seller_city))                as city,
        upper(trim(seller_state))               as state
    from source

)

select * from renamed
