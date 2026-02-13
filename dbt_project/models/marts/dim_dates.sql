with date_spine as (

    {{
        dbt_utils.date_spine(
            datepart="day",
            start_date="cast('2016-01-01' as date)",
            end_date="cast('2019-12-31' as date)"
        )
    }}

),

final as (

    select
        cast(to_char(date_day, 'YYYYMMDD') as integer)    as date_key,
        cast(date_day as date)                             as date_day,
        dayofweekiso(date_day) - 1                         as day_of_week,
        dayname(date_day)                                  as day_of_week_name,
        day(date_day)                                      as day_of_month,
        dayofyear(date_day)                                as day_of_year,
        weekiso(date_day)                                  as week_of_year,
        month(date_day)                                    as month_number,
        monthname(date_day)                                as month_name,
        quarter(date_day)                                  as quarter_number,
        year(date_day)                                     as year_number,
        case
            when dayofweekiso(date_day) in (6, 7) then true
            else false
        end                                                as is_weekend
    from date_spine

)

select * from final
