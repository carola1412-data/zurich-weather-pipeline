"""Orchestration: extract, load, transform, check, report."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import duckdb

from . import ingest, quality, report, transform
from .config import ARCHIVE_LAG_DAYS, DB_PATH, DOCS_DIR, PROCESSED_DIR, RAW_DIR


def run(
    days: int = 365,
    db_path: Path = DB_PATH,
    raw_dir: Path = RAW_DIR,
    docs_dir: Path = DOCS_DIR,
    processed_dir: Path = PROCESSED_DIR,
    from_file: Path | None = None,
) -> list[quality.CheckResult]:
    """Run the whole pipeline. With from_file, replay a saved API response
    instead of calling the API (useful offline and in tests)."""
    if from_file is not None:
        payload = json.loads(Path(from_file).read_text(encoding="utf-8"))
        print(f"[extract] replaying {from_file}")
    else:
        end = date.today() - timedelta(days=ARCHIVE_LAG_DAYS)
        start = end - timedelta(days=days - 1)
        print(f"[extract] downloading {start} to {end} from Open-Meteo")
        payload = ingest.fetch(start, end)
        saved = ingest.save_raw(payload, start, end, raw_dir)
        print(f"[extract] raw response saved to {saved}")

    rows = ingest.parse_hourly(payload)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    try:
        loaded = ingest.load_raw(con, rows)
        print(f"[load] {loaded} hourly rows loaded")

        for name in transform.run_sql_models(con):
            print(f"[transform] {name}")

        results = quality.run_checks(con)
        for r in results:
            status = "pass" if r.passed else ("FAIL" if r.check.severity == "error" else "warn")
            print(f"[quality] {status:4} {r.check.name} ({r.violations})")

        processed_dir.mkdir(parents=True, exist_ok=True)
        csv_path = processed_dir / "daily_weather.csv"
        con.execute(f"copy daily_weather to '{csv_path}' (header, delimiter ',')")
        print(f"[export] {csv_path}")

        if quality.has_errors(results):
            print("[report] skipped because a quality check failed")
        else:
            page = report.build_report(con, results, docs_dir)
            print(f"[report] {page}")
        return results
    finally:
        con.close()
