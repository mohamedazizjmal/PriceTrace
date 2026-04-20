"""Tests for final-mile completion checklist helpers."""

from __future__ import annotations

import json
from pathlib import Path

from price_tracker.finalize import evaluate_final_mile_checklist


def _write_valid_targets(path: Path) -> None:
    """Write a minimal non-placeholder targets JSON file."""
    path.write_text(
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


def _write_required_artifacts(processed_dir: Path) -> None:
    """Create placeholder files for required artifact patterns."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    (processed_dir / "weekly_price_report_20260420_120000.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (processed_dir / "project_metrics_20260420_120000.json").write_text("{}", encoding="utf-8")
    (processed_dir / "quality_gates_20260420_120000.json").write_text("{}", encoding="utf-8")
    (processed_dir / "portfolio_bundle_manifest_20260420_120000.json").write_text("{}", encoding="utf-8")
    (processed_dir / "executive_summary_20260420_120000.md").write_text("# Summary\n", encoding="utf-8")


def test_evaluate_final_mile_checklist_passes_when_all_evidence_exists(tmp_path: Path) -> None:
    """Checklist should pass when targets, artifacts, and screenshots are complete."""
    targets_path = tmp_path / "scrape_targets.json"
    processed_dir = tmp_path / "processed"
    screenshots_dir = tmp_path / "screenshots"

    _write_valid_targets(targets_path)
    _write_required_artifacts(processed_dir)
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    (screenshots_dir / "dashboard-overview.png").write_bytes(b"png")
    (screenshots_dir / "dashboard-health.png").write_bytes(b"png")

    report = evaluate_final_mile_checklist(
        targets_path=targets_path,
        processed_dir=processed_dir,
        screenshots_dir=screenshots_dir,
        required_screenshot_count=2,
    )

    assert report["overall_pass"] is True
    assert report["missing_items"] == []


def test_evaluate_final_mile_checklist_fails_with_placeholder_target(tmp_path: Path) -> None:
    """Checklist should fail when targets still use placeholder example.com URLs."""
    targets_path = tmp_path / "scrape_targets.json"
    processed_dir = tmp_path / "processed"
    screenshots_dir = tmp_path / "screenshots"

    targets_path.write_text(
        json.dumps(
            [
                {
                    "product_url": "https://example.com/product-1",
                    "title_selector": "h1",
                    "price_selector": ".price",
                    "currency": "USD",
                    "price_locale": "en_US",
                }
            ]
        ),
        encoding="utf-8",
    )
    _write_required_artifacts(processed_dir)
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    (screenshots_dir / "dashboard-overview.png").write_bytes(b"png")
    (screenshots_dir / "dashboard-health.png").write_bytes(b"png")

    report = evaluate_final_mile_checklist(
        targets_path=targets_path,
        processed_dir=processed_dir,
        screenshots_dir=screenshots_dir,
        required_screenshot_count=2,
    )

    assert report["overall_pass"] is False
    assert any("placeholder" in item.lower() for item in report["missing_items"])


def test_evaluate_final_mile_checklist_fails_when_artifacts_missing(tmp_path: Path) -> None:
    """Checklist should flag missing generated artifacts and screenshots."""
    targets_path = tmp_path / "scrape_targets.json"
    processed_dir = tmp_path / "processed"
    screenshots_dir = tmp_path / "screenshots"

    _write_valid_targets(targets_path)
    processed_dir.mkdir(parents=True, exist_ok=True)
    screenshots_dir.mkdir(parents=True, exist_ok=True)

    report = evaluate_final_mile_checklist(
        targets_path=targets_path,
        processed_dir=processed_dir,
        screenshots_dir=screenshots_dir,
        required_screenshot_count=2,
    )

    assert report["overall_pass"] is False
    assert any("Missing artifact" in item for item in report["missing_items"])
    assert any("screenshots" in item for item in report["missing_items"])
