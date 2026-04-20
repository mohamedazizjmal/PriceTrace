"""Shared project configuration values and filesystem paths."""

from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
DB_PATH: Path = DATA_DIR / "price_tracker.sqlite3"
SCRAPE_TARGETS_PATH: Path = RAW_DATA_DIR / "scrape_targets.json"
