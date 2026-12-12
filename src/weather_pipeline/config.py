"""Static configuration for the Zurich weather pipeline."""

from pathlib import Path

# Zurich city centre
LATITUDE = 47.3769
LONGITUDE = 8.5417
LOCAL_TZ = "Europe/Zurich"

# Open-Meteo variable name -> column name used in this project
HOURLY_VARIABLES = {
    "temperature_2m": "temperature_c",
    "relative_humidity_2m": "humidity_pct",
    "precipitation": "precipitation_mm",
    "wind_speed_10m": "wind_kmh",
}

# Historical reanalysis API (free, no API key, non-commercial use).
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# The archive lags a few days behind real time.
ARCHIVE_LAG_DAYS = 5

ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = ROOT / "sql"
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "weather.duckdb"
PROCESSED_DIR = ROOT / "data" / "processed"
DOCS_DIR = ROOT / "docs"
