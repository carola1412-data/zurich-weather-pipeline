"""Extract: download hourly weather from Open-Meteo and load it into DuckDB."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

from .config import (
    ARCHIVE_URL,
    HOURLY_VARIABLES,
    LATITUDE,
    LONGITUDE,
)

RAW_TABLE_DDL = """
create table if not exists raw_weather_hourly (
    time_utc         timestamp,
    temperature_c    double,
    humidity_pct     double,
    precipitation_mm double,
    wind_kmh         double,
    ingested_at      timestamp
)
"""


def build_url(start: date, end: date) -> str:
    """Build the archive API URL. Timestamps are requested in UTC on purpose:
    local time has ambiguous hours on daylight-saving days, so we convert to
    Europe/Zurich later, in SQL."""
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "hourly": ",".join(HOURLY_VARIABLES),
        "timezone": "GMT",
    }
    return f"{ARCHIVE_URL}?{urllib.parse.urlencode(params)}"


def fetch(start: date, end: date, timeout: int = 60) -> dict:
    """Download the raw JSON payload."""
    request = urllib.request.Request(
        build_url(start, end),
        headers={"User-Agent": "zurich-weather-pipeline/0.1 (portfolio project)"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
        return json.load(response)


def save_raw(payload: dict, start: date, end: date, raw_dir: Path) -> Path:
    """Keep the untouched API response so any run can be replayed."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"open_meteo_{start.isoformat()}_{end.isoformat()}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def parse_hourly(payload: dict) -> list[tuple]:
    """Turn the API payload into rows: (time_utc, temp, humidity, precip, wind).

    Raises ValueError if the payload does not have the expected shape, so a
    changed API fails loudly instead of loading garbage.
    """
    try:
        hourly = payload["hourly"]
        times = hourly["time"]
        columns = [hourly[name] for name in HOURLY_VARIABLES]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Unexpected API response, missing {exc}") from exc

    if any(len(column) != len(times) for column in columns):
        raise ValueError("Hourly series have different lengths")

    rows = []
    for index, time_text in enumerate(times):
        time_utc = datetime.fromisoformat(time_text)
        rows.append((time_utc, *(column[index] for column in columns)))
    return rows


def load_raw(con, rows: list[tuple]) -> int:
    """Append rows to the raw table, stamping when they were loaded."""
    con.execute(RAW_TABLE_DDL)
    ingested_at = datetime.now(timezone.utc).replace(tzinfo=None)
    con.executemany(
        "insert into raw_weather_hourly values (?, ?, ?, ?, ?, ?)",
        [(*row, ingested_at) for row in rows],
    )
    return len(rows)
