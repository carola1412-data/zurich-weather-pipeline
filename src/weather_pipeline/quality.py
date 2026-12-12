"""Data quality checks. Each check counts the rows that break a rule."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Check:
    name: str
    severity: str  # "error" stops the pipeline, "warn" is only reported
    description: str
    sql: str  # returns one number: how many rows violate the rule


@dataclass(frozen=True)
class CheckResult:
    check: Check
    violations: int

    @property
    def passed(self) -> bool:
        return self.violations == 0


CHECKS = [
    Check(
        "timestamp_not_null",
        "error",
        "Every hourly row has a timestamp",
        "select count(*) from stg_weather_hourly where ts_utc is null",
    ),
    Check(
        "timestamp_unique",
        "error",
        "No hour appears twice after de-duplication",
        "select count(*) - count(distinct ts_utc) from stg_weather_hourly",
    ),
    Check(
        "temperature_in_range",
        "error",
        "Temperature is between -40 and 45 degrees C",
        "select count(*) from stg_weather_hourly "
        "where temperature_c < -40 or temperature_c > 45",
    ),
    Check(
        "humidity_in_range",
        "error",
        "Relative humidity is between 0 and 100 percent",
        "select count(*) from stg_weather_hourly "
        "where humidity_pct < 0 or humidity_pct > 100",
    ),
    Check(
        "precipitation_not_negative",
        "error",
        "Precipitation is never negative",
        "select count(*) from stg_weather_hourly where precipitation_mm < 0",
    ),
    Check(
        "wind_not_negative",
        "error",
        "Wind speed is never negative",
        "select count(*) from stg_weather_hourly where wind_kmh < 0",
    ),
    Check(
        "no_missing_temperature",
        "warn",
        "Temperature is present for every hour",
        "select count(*) from stg_weather_hourly where temperature_c is null",
    ),
    Check(
        "days_are_complete",
        "warn",
        "Every day between the first and the last has 23 to 25 hourly readings "
        "(the two edge days can be partial because the request is in UTC)",
        "select count(*) from daily_weather where not is_complete "
        "and day > (select min(day) from daily_weather) "
        "and day < (select max(day) from daily_weather)",
    ),
]


def run_checks(con, checks: list[Check] = CHECKS) -> list[CheckResult]:
    results = []
    for check in checks:
        violations = con.execute(check.sql).fetchone()[0]
        results.append(CheckResult(check, int(violations)))
    return results


def has_errors(results: list[CheckResult]) -> bool:
    return any(r.check.severity == "error" and not r.passed for r in results)
