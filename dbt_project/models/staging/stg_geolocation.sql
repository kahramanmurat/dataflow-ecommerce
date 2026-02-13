with source as (

    select * from {{ source('raw', 'geolocation') }}

),

deduplicated as (

    select
        geolocation_zip_code_prefix             as zip_code_prefix,
        avg(cast(geolocation_lat as float))     as latitude,
        avg(cast(geolocation_lng as float))     as longitude,
        upper(trim(max(geolocation_city)))      as city,
        upper(trim(max(geolocation_state)))     as state
    from source
    group by geolocation_zip_code_prefix

)

select * from deduplicated
