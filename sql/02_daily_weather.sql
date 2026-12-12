-- Mart: one row per local day.
-- A day normally has 24 hourly readings, 23 or 25 on daylight-saving changes.
-- Days outside 23..25 are flagged incomplete and excluded from monthly stats.
create or replace table daily_weather as
select
    cast(ts_local as date)                         as day,
    count(*)                                       as hours_observed,
    count(*) between 23 and 25                     as is_complete,
    round(min(temperature_c), 1)                   as temp_min_c,
    round(avg(temperature_c), 1)                   as temp_avg_c,
    round(max(temperature_c), 1)                   as temp_max_c,
    round(sum(precipitation_mm), 1)                as precipitation_mm,
    coalesce(sum(precipitation_mm) >= 1.0, false)  as is_rainy_day,
    round(avg(humidity_pct), 0)                    as humidity_avg_pct,
    round(max(wind_kmh), 1)                        as wind_max_kmh
from stg_weather_hourly
group by 1
order by 1;
