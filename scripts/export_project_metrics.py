"""CLI entrypoint to export project KPI metrics as JSON."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH, PROCESSED_DATA_DIR
from price_tracker.reporting import export_project_metrics_json


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for project metrics export."""
    parser = argparse.ArgumentParser(
        description="Export project KPI metrics to JSON from SQLite data."
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DB_PATH,
        help="Path to the SQLite database file.",
    )
    parser.add_argument(
        "--output-path",
        type=Path,
        default=None,
        help="Optional output JSON path. Defaults to data/processed/project_metrics_<date>.json",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Export aggregate project metrics into the processed data folder."""
    args = parse_args(argv)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    default_output_path: Path = PROCESSED_DATA_DIR / f"project_metrics_{timestamp}.json"
    output_path: Path = args.output_path if args.output_path is not None else default_output_path

    saved_path = export_project_metrics_json(db_path=args.db_path, output_path=output_path)
    print(f"Project metrics exported: {saved_path}")


if __name__ == "__main__":
    main()
