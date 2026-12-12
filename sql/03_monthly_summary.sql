-- Mart: one row per month, built only from complete days.
create or replace table monthly_summary as
select
    cast(date_trunc('month', day) as date)  as month,
    count(*)                                as days,
    round(avg(temp_avg_c), 1)               as temp_avg_c,
    min(temp_min_c)                         as temp_min_c,
    max(temp_max_c)                         as temp_max_c,
    round(sum(precipitation_mm), 1)         as precipitation_mm,
    sum(cast(is_rainy_day as integer))      as rainy_days
from daily_weather
where is_complete
group by 1
order by 1;
