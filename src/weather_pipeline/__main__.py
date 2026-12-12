"""Command line: python -m weather_pipeline run [--days 365] [--from-file raw.json]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import pipeline, quality


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="weather_pipeline", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run_cmd = sub.add_parser("run", help="run the full pipeline")
    run_cmd.add_argument("--days", type=int, default=365, help="how many days of history (default 365)")
    run_cmd.add_argument("--from-file", type=Path, help="replay a saved API response instead of downloading")
    args = parser.parse_args(argv)

    results = pipeline.run(days=args.days, from_file=args.from_file)
    return 1 if quality.has_errors(results) else 0


if __name__ == "__main__":
    sys.exit(main())
