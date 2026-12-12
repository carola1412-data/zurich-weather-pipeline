"""Transform: run the SQL files in order (staging, then marts)."""

from __future__ import annotations

from pathlib import Path

from .config import SQL_DIR


def run_sql_models(con, sql_dir: Path = SQL_DIR) -> list[str]:
    """Execute every sql/NN_*.sql file in filename order. Returns the file names run."""
    executed = []
    for path in sorted(sql_dir.glob("[0-9][0-9]_*.sql")):
        con.execute(path.read_text(encoding="utf-8"))
        executed.append(path.name)
    return executed
