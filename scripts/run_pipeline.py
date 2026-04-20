"""Entry point for running the price tracking pipeline manually."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH
from price_tracker.logging_config import configure_logger
from price_tracker.pipeline import run_pipeline_once
from price_tracker.targets import get_scrape_targets


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for one manual pipeline run."""
    parser = argparse.ArgumentParser(description="Run one scraping pipeline cycle.")
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument(
        "--targets-path",
        type=Path,
        default=None,
        help=(
            "Optional JSON targets path. Overrides default data/raw/scrape_targets.json "
            "and PRICE_TRACKER_TARGETS_PATH."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Run one scraping pipeline cycle with configured targets.

    Configure product URLs and selectors in data/raw/scrape_targets.json.
    """
    args = parse_args(argv)
    logger = configure_logger()
    targets = get_scrape_targets(config_path=args.targets_path)

    inserted_count: int = run_pipeline_once(targets=targets, db_path=args.db_path)
    logger.info("Pipeline completed. Inserted records: %s", inserted_count)


if __name__ == "__main__":
    main()
