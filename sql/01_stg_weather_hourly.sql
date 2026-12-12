-- Staging layer: one clean row per hour.
-- * Re-loading the same period never creates duplicates: keep the latest load.
-- * Times arrive in UTC; convert to Zurich local time here.
create or replace table stg_weather_hourly as
select
    time_utc                                           as ts_utc,
    timezone('Europe/Zurich', timezone('UTC', time_utc)) as ts_local,
    temperature_c,
    humidity_pct,
    precipitation_mm,
    wind_kmh
from raw_weather_hourly
qualify row_number() over (partition by time_utc order by ingested_at desc) = 1
order by time_utc;
