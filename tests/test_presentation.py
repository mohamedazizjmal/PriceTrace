"""Tests for README presentation helpers."""

from __future__ import annotations

import pytest

from price_tracker.presentation import build_results_snapshot_markdown, update_markdown_section


def test_build_results_snapshot_markdown_contains_core_fields() -> None:
    """Render expected metrics and quality status lines."""
    metrics = {
        "generated_at_utc": "2026-04-20T12:00:00+00:00",
        "tracked_products": 3,
        "total_price_records": 42,
        "total_pipeline_runs": 10,
        "pipeline_success_rate_percent": 90.0,
        "avg_errors_per_run": 0.2,
        "latest_scrape_at": "2026-04-20T09:00:00+00:00",
    }
    quality = {"pass": True, "failure_reasons": []}

    markdown_block = build_results_snapshot_markdown(metrics, quality)

    assert "Tracked products: 3" in markdown_block
    assert "Total price records: 42" in markdown_block
    assert "Pipeline success rate: 90.00%" in markdown_block
    assert "Quality gates status: PASS" in markdown_block


def test_update_markdown_section_replaces_only_targeted_block() -> None:
    """Replace content between markers and preserve surrounding text."""
    content = "Header\n<!-- RESULTS_SNAPSHOT:START -->\nOld\n<!-- RESULTS_SNAPSHOT:END -->\nFooter"

    updated = update_markdown_section(
        content=content,
        start_marker="<!-- RESULTS_SNAPSHOT:START -->",
        end_marker="<!-- RESULTS_SNAPSHOT:END -->",
        new_section="New content",
    )

    assert "Header" in updated
    assert "Footer" in updated
    assert "New content" in updated
    assert "Old" not in updated


def test_update_markdown_section_raises_when_markers_missing() -> None:
    """Raise explicit error when markers do not exist in content."""
    with pytest.raises(ValueError, match="markers not found"):
        update_markdown_section(
            content="No markers here",
            start_marker="<!-- START -->",
            end_marker="<!-- END -->",
            new_section="Anything",
        )
