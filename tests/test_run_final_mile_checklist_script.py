"""Subprocess tests for final-mile checklist CLI script."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def _seed_passing_inputs(base_dir: Path) -> tuple[Path, Path, Path]:
    """Create valid targets, artifacts, and screenshots for passing CLI run."""
    targets_path = base_dir / "scrape_targets.json"
    processed_dir = base_dir / "processed"
    screenshots_dir = base_dir / "screenshots"

    targets_path.write_text(
        json.dumps(
            [
                {
                    "product_url": "https://shop.example.org/item-a",
                    "title_selector": "h1",
                    "price_selector": ".price",
                    "currency": "USD",
                    "price_locale": "en_US",
                }
            ]
        ),
        encoding="utf-8",
    )

    processed_dir.mkdir(parents=True, exist_ok=True)
    (processed_dir / "weekly_price_report_20260420_120000.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (processed_dir / "project_metrics_20260420_120000.json").write_text("{}", encoding="utf-8")
    (processed_dir / "quality_gates_20260420_120000.json").write_text("{}", encoding="utf-8")
    (processed_dir / "portfolio_bundle_manifest_20260420_120000.json").write_text("{}", encoding="utf-8")
    (processed_dir / "executive_summary_20260420_120000.md").write_text("# Summary\n", encoding="utf-8")

    screenshots_dir.mkdir(parents=True, exist_ok=True)
    (screenshots_dir / "overview.png").write_bytes(b"png")
    (screenshots_dir / "health.png").write_bytes(b"png")

    return targets_path, processed_dir, screenshots_dir


def test_run_final_mile_checklist_json_output_pass(tmp_path: Path) -> None:
    """CLI should return success and JSON payload when checklist passes."""
    project_root = Path(__file__).resolve().parents[1]
    script_path = project_root / "scripts" / "run_final_mile_checklist.py"
    targets_path, processed_dir, screenshots_dir = _seed_passing_inputs(tmp_path)

    result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--targets-path",
            str(targets_path),
            "--processed-dir",
            str(processed_dir),
            "--screenshots-dir",
            str(screenshots_dir),
            "--required-screenshots",
            "2",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=project_root,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["overall_pass"] is True


def test_run_final_mile_checklist_json_output_fail(tmp_path: Path) -> None:
    """CLI should return non-zero when checklist fails."""
    project_root = Path(__file__).resolve().parents[1]
    script_path = project_root / "scripts" / "run_final_mile_checklist.py"

    targets_path = tmp_path / "scrape_targets.json"
    targets_path.write_text("[]", encoding="utf-8")
    processed_dir = tmp_path / "processed"
    screenshots_dir = tmp_path / "screenshots"
    processed_dir.mkdir(parents=True, exist_ok=True)
    screenshots_dir.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--targets-path",
            str(targets_path),
            "--processed-dir",
            str(processed_dir),
            "--screenshots-dir",
            str(screenshots_dir),
            "--required-screenshots",
            "2",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=project_root,
    )

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["overall_pass"] is False
    assert payload["missing_items"]
