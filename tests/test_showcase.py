"""Tests for end-to-end showcase orchestration helpers and CLI."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from price_tracker.showcase import run_end_to_end_showcase


def test_run_end_to_end_showcase_generates_outputs(tmp_path: Path) -> None:
    """Generate seeded data, bundle artifacts, and summary in one call."""
    db_path: Path = tmp_path / "showcase.sqlite3"
    output_dir: Path = tmp_path / "showcase_out"

    result = run_end_to_end_showcase(
        db_path=db_path,
        output_dir=output_dir,
        demo_days=5,
        demo_products=2,
        run_tests=False,
        min_success_rate=50.0,
        max_avg_errors_per_run=1.0,
        min_runs=1,
        max_age_hours=72.0,
        min_records=1,
    )

    assert result["seeded"]["price_history_rows"] == 10
    assert Path(result["bundle_manifest_path"]).exists()
    assert Path(result["executive_summary_path"]).exists()


def test_run_end_to_end_showcase_script_json_output(tmp_path: Path) -> None:
    """Run showcase script as subprocess and verify JSON payload."""
    db_path: Path = tmp_path / "showcase_script.sqlite3"
    output_dir: Path = tmp_path / "showcase_script_out"

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_end_to_end_showcase.py"
    command = [
        sys.executable,
        str(script_path),
        "--db-path",
        str(db_path),
        "--output-dir",
        str(output_dir),
        "--demo-days",
        "4",
        "--demo-products",
        "2",
        "--skip-tests",
        "--min-success-rate",
        "50",
        "--max-avg-errors",
        "1.0",
        "--min-runs",
        "1",
        "--max-age-hours",
        "72",
        "--min-records",
        "1",
        "--json",
    ]

    result = subprocess.run(command, check=True, capture_output=True, text=True)

    payload = json.loads(result.stdout)
    assert payload["release_ready"] is True
    assert payload["seeded"]["pipeline_runs_rows"] == 4
    assert Path(payload["bundle_manifest_path"]).exists()
