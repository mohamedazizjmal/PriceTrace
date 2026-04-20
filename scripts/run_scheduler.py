"""Run the scraping pipeline on a daily schedule."""

import sys
import time
from pathlib import Path

import schedule

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH
from price_tracker.logging_config import configure_logger
from price_tracker.pipeline import run_pipeline_once
from price_tracker.targets import get_scrape_targets

LOGGER = configure_logger()


def run_daily_job() -> None:
    """Execute one scheduled scraping run and print a summary."""
    try:
        inserted_count: int = run_pipeline_once(
            targets=get_scrape_targets(),
            db_path=DB_PATH,
        )
        LOGGER.info("Scheduled run completed. Inserted records: %s", inserted_count)
    except RuntimeError as exc:
        LOGGER.error("Scheduled run failed with runtime error: %s", exc)
    except ValueError as exc:
        LOGGER.error("Scheduled run failed with parsing error: %s", exc)


def main() -> None:
    """Start a long-running scheduler process for daily scraping."""
    schedule.every().day.at("09:00").do(run_daily_job)
    LOGGER.info("Scheduler started. Daily run configured at 09:00.")

    # Run once at startup so you do not need to wait until tomorrow.
    run_daily_job()

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        LOGGER.info("Scheduler stopped by user.")


if __name__ == "__main__":
    main()
