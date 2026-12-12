# Zurich weather pipeline

A small, end-to-end data pipeline for Zurich weather: it downloads hourly data, loads it into a database, builds clean tables with SQL, checks the data quality and publishes a static dashboard.

It is a portfolio project. The goal is to show the building blocks of an analytics pipeline on a dataset small enough to read in one sitting.

## What it does

```mermaid
flowchart LR
    A[Open-Meteo archive API] -->|hourly JSON, UTC| B[data/raw]
    B --> C[(DuckDB raw_weather_hourly)]
    C -->|01 staging| D[stg_weather_hourly]
    D -->|02 daily mart| E[daily_weather]
    E -->|03 monthly mart| F[monthly_summary]
    D --> Q{Quality checks}
    E --> Q
    E --> G[docs/index.html dashboard]
    E --> H[data/processed/daily_weather.csv]
```

| Step | Code | What happens |
|------|------|--------------|
| Extract | `src/weather_pipeline/ingest.py` | Downloads hourly temperature, humidity, precipitation and wind for Zurich. The raw response is saved untouched so any run can be replayed. |
| Load | `ingest.load_raw` | Appends rows to a raw table and stamps the load time. |
| Transform | `sql/*.sql` | Staging removes duplicates and converts UTC to Europe/Zurich time. Marts aggregate to days and months. |
| Check | `src/weather_pipeline/quality.py` | Eight rules: not null, unique, value ranges, completeness. Errors stop the report, warnings are shown. |
| Report | `src/weather_pipeline/report.py` | Writes a single-page dashboard with charts, a monthly table and the check results. |

## Design decisions

- **Raw layer is never edited.** Staging is rebuilt from it, so a bug in SQL can be fixed and replayed.
- **Idempotent loads.** Running the same period twice does not create duplicate hours: staging keeps the latest load of each hour.
- **UTC in, local time in SQL.** Local time has a missing hour in spring and a repeated hour in autumn. The data is requested in UTC and converted in SQL, so every hour is unique. A test covers the spring change on 29 March 2026, where the day has 23 hours.
- **Fail loudly.** If the API response changes shape, parsing raises an error instead of loading wrong data.
- **Errors versus warnings.** An impossible value (for example 99 degrees C) stops the pipeline. A missing hour is only reported, and incomplete days are left out of monthly statistics.

## Run it

```bash
git clone https://github.com/carola1412-data/zurich-weather-pipeline
cd zurich-weather-pipeline
make install
make run      # downloads the last 365 days, builds tables, writes docs/index.html
make test
```

Open `docs/index.html` in a browser to see the dashboard (the version in this repository was built from real data for 8 December 2025 to 7 December 2026). It uses no external libraries, so it also works offline. To replay a saved response without internet: `PYTHONPATH=src python3 -m weather_pipeline run --from-file data/raw/<file>.json`.

## Automation

A GitHub Actions workflow (`.github/workflows/daily.yml`) runs every day at 04:17 UTC: it runs the tests, re-runs the pipeline on the latest 365 days, and commits the refreshed dashboard and CSV. GitHub Pages then publishes the new version. If a data quality check fails, nothing is committed and the dashboard keeps its last good version. You can also start it by hand from the Actions tab.

## Tests

`make test` runs 8 tests on synthetic values shaped like the API response. They check parsing, de-duplication, the daily aggregation against an independent calculation (including the daylight-saving day), the quality rules and report generation.

## Next steps

- Move the SQL models to **dbt**, with built-in tests and documentation.
- Run the same transformations on **Databricks** (Free Edition) with PySpark and Delta tables.
- Add air-quality data from the same area and compare it with the weather.

## Data

Weather data by [Open-Meteo.com](https://open-meteo.com/), licensed CC BY 4.0. The archive is based on reanalysis data and lags a few days behind real time, so the pipeline stops five days before today.
