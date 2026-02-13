-- Test: All revenue values in fct_revenue should be positive
select
    date_day,
    total_revenue
from {{ ref('fct_revenue') }}
where total_revenue < 0
