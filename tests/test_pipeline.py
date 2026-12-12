"""Tests use SYNTHETIC weather values shaped like the Open-Meteo response.
They check the pipeline logic, not real weather."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import duckdb
import pytest

from weather_pipeline import ingest, quality, report, transform


def synthetic_payload(start_utc: datetime, hours: int) -> dict:
    """Fake hourly series, same keys as the real API (times in UTC)."""
    times, temp, hum, rain, wind = [], [], [], [], []
    for i in range(hours):
        t = start_utc + timedelta(hours=i)
        times.append(t.strftime("%Y-%m-%dT%H:%M"))
        temp.append(round(5 + (i % 24) * 0.5 + i * 0.01, 2))
        hum.append(60 + (i % 10))
        rain.append(0.5 if i % 7 == 0 else 0.0)
        wind.append(10 + (i % 5))
    return {
        "hourly": {
            "time": times,
            "temperature_2m": temp,
            "relative_humidity_2m": hum,
            "precipitation": rain,
            "wind_speed_10m": wind,
        }
    }


# Covers the spring daylight-saving change (Sunday 29 March 2026).
START = datetime(2026, 3, 27, 23, 0)  # = 28 March 00:00 local time
PAYLOAD = synthetic_payload(START, 24 * 4)


@pytest.fixture()
def con():
    connection = duckdb.connect(":memory:")
    yield connection
    connection.close()


def load_and_transform(con, payload=PAYLOAD):
    ingest.load_raw(con, ingest.parse_hourly(payload))
    transform.run_sql_models(con)


def test_build_url_uses_utc_and_all_variables():
    url = ingest.build_url(date(2026, 1, 1), date(2026, 1, 31))
    assert "timezone=GMT" in url
    assert "start_date=2026-01-01" in url and "end_date=2026-01-31" in url
    for name in ("temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m"):
        assert name in url


def test_parse_hourly_rejects_unexpected_shape():
    with pytest.raises(ValueError):
        ingest.parse_hourly({"error": True})
    broken = json.loads(json.dumps(PAYLOAD))
    broken["hourly"]["precipitation"].pop()
    with pytest.raises(ValueError):
        ingest.parse_hourly(broken)


def test_reloading_the_same_data_does_not_duplicate_hours(con):
    load_and_transform(con)
    load_and_transform(con)  # second load of the same period
    raw_rows = con.execute("select count(*) from raw_weather_hourly").fetchone()[0]
    staged = con.execute("select count(*) from stg_weather_hourly").fetchone()[0]
    assert raw_rows == 2 * len(PAYLOAD["hourly"]["time"])
    assert staged == len(PAYLOAD["hourly"]["time"])


def test_daily_table_matches_an_independent_calculation(con):
    load_and_transform(con)
    zurich = ZoneInfo("Europe/Zurich")
    expected = defaultdict(list)
    for t, temp in zip(PAYLOAD["hourly"]["time"], PAYLOAD["hourly"]["temperature_2m"]):
        local = datetime.fromisoformat(t).replace(tzinfo=timezone.utc).astimezone(zurich)
        expected[local.date()].append(temp)

    rows = con.execute(
        "select day, hours_observed, temp_max_c, temp_min_c from daily_weather order by day"
    ).fetchall()
    assert [r[0] for r in rows] == sorted(expected)
    for day, hours, tmax, tmin in rows:
        assert hours == len(expected[day])
        assert tmax == round(max(expected[day]), 1)
        assert tmin == round(min(expected[day]), 1)

    # 29 March has only 23 hours because the clocks jump forward.
    hours_on_dst_day = dict((r[0], r[1]) for r in rows)[date(2026, 3, 29)]
    assert hours_on_dst_day == 23


def test_clean_data_passes_all_error_checks(con):
    load_and_transform(con)
    results = quality.run_checks(con)
    assert not quality.has_errors(results)


def test_impossible_temperature_is_caught(con):
    bad = json.loads(json.dumps(PAYLOAD))
    bad["hourly"]["temperature_2m"][5] = 99.0
    load_and_transform(con, bad)
    results = {r.check.name: r for r in quality.run_checks(con)}
    assert results["temperature_in_range"].violations == 1
    assert quality.has_errors(list(results.values()))


def test_gap_inside_the_series_is_a_warning_not_an_error(con):
    gappy = json.loads(json.dumps(PAYLOAD))
    for series in gappy["hourly"].values():
        del series[40:50]  # ten missing hours in the middle of the period
    load_and_transform(con, gappy)
    results = {r.check.name: r for r in quality.run_checks(con)}
    assert results["days_are_complete"].violations >= 1
    assert not quality.has_errors(list(results.values()))
    # Incomplete days are left out of the monthly summary.
    days_in_month = con.execute("select sum(days) from monthly_summary").fetchone()[0]
    all_days = con.execute("select count(*) from daily_weather").fetchone()[0]
    assert days_in_month < all_days


def test_partial_edge_days_do_not_raise_a_warning(con):
    short = synthetic_payload(START, 24 * 2 + 10)  # last day only has a few hours
    load_and_transform(con, short)
    results = {r.check.name: r for r in quality.run_checks(con)}
    assert results["days_are_complete"].violations == 0


def test_report_is_written(con, tmp_path):
    load_and_transform(con)
    results = quality.run_checks(con)
    page = report.build_report(con, results, tmp_path)
    text = page.read_text(encoding="utf-8")
    assert page.name == "index.html"
    assert "Zurich weather" in text and "temperature_in_range" in text
