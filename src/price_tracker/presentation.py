"""Presentation helpers for README and portfolio-facing summaries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from price_tracker.queries import fetch_audit_events, fetch_pipeline_runs, fetch_price_history
from price_tracker.reporting import build_project_metrics, evaluate_quality_gates

RESULTS_SNAPSHOT_START_MARKER = "<!-- RESULTS_SNAPSHOT:START -->"
RESULTS_SNAPSHOT_END_MARKER = "<!-- RESULTS_SNAPSHOT:END -->"


def build_results_snapshot_markdown(
    project_metrics: dict[str, Any],
    quality_gates: dict[str, Any],
) -> str:
    """Build a compact markdown block with current project results.

    Args:
        project_metrics: Aggregated metrics dictionary.
        quality_gates: Combined quality gate payload.

    Returns:
        Markdown string for README insertion.
    """
    quality_status = "PASS" if quality_gates.get("pass") else "FAIL"

    lines: list[str] = [
        f"- Generated at (UTC): {project_metrics.get('generated_at_utc')}",
        f"- Tracked products: {project_metrics.get('tracked_products', 0)}",
        f"- Total price records: {project_metrics.get('total_price_records', 0)}",
        f"- Total pipeline runs: {project_metrics.get('total_pipeline_runs', 0)}",
        (
            "- Pipeline success rate: "
            f"{float(project_metrics.get('pipeline_success_rate_percent', 0.0)):.2f}%"
        ),
        f"- Avg errors per run: {float(project_metrics.get('avg_errors_per_run', 0.0)):.2f}",
        f"- Latest scrape timestamp: {project_metrics.get('latest_scrape_at')}",
        f"- Quality gates status: {quality_status}",
    ]

    if quality_gates.get("failure_reasons"):
        lines.append("- Quality gate reasons:")
        for reason in quality_gates["failure_reasons"]:
            lines.append(f"  - {reason}")

    return "\n".join(lines)


def update_markdown_section(
    content: str,
    start_marker: str,
    end_marker: str,
    new_section: str,
) -> str:
    """Replace the markdown section between start and end markers.

    Args:
        content: Existing file content.
        start_marker: Marker indicating section start.
        end_marker: Marker indicating section end.
        new_section: Replacement section text.

    Returns:
        Updated content with replaced section.

    Raises:
        ValueError: If markers are missing or ordered incorrectly.
    """
    start_index = content.find(start_marker)
    end_index = content.find(end_marker)

    if start_index == -1 or end_index == -1:
        raise ValueError("README markers not found for results snapshot section.")
    if end_index <= start_index:
        raise ValueError("README results snapshot markers are in an invalid order.")

    section_start = start_index + len(start_marker)
    return content[:section_start] + "\n" + new_section + "\n" + content[end_index:]


def update_readme_results_snapshot(
    db_path: Path,
    readme_path: Path,
    min_success_rate: float = 80.0,
    max_avg_errors_per_run: float = 1.0,
    min_runs: int = 5,
    max_age_hours: float = 26.0,
    min_records: int = 1,
) -> Path:
    """Refresh README results snapshot markers using current SQLite metrics.

    Args:
        db_path: SQLite database path.
        readme_path: README file path containing snapshot markers.
        min_success_rate: Reliability gate threshold.
        max_avg_errors_per_run: Reliability gate threshold.
        min_runs: Minimum run count threshold.
        max_age_hours: Freshness gate threshold.
        min_records: Minimum record threshold.

    Returns:
        README path that was updated.
    """
    history_data = fetch_price_history(db_path)
    audit_events = fetch_audit_events(db_path)
    pipeline_runs = fetch_pipeline_runs(db_path)

    metrics = build_project_metrics(
        history_data=history_data,
        audit_events=audit_events,
        pipeline_runs=pipeline_runs,
    )
    quality = evaluate_quality_gates(
        history_data=history_data,
        pipeline_runs=pipeline_runs,
        min_success_rate=min_success_rate,
        max_avg_errors_per_run=max_avg_errors_per_run,
        min_runs=min_runs,
        max_age_hours=max_age_hours,
        min_records=min_records,
    )

    snapshot_block = build_results_snapshot_markdown(metrics, quality)
    existing_content = readme_path.read_text(encoding="utf-8")
    updated_content = update_markdown_section(
        content=existing_content,
        start_marker=RESULTS_SNAPSHOT_START_MARKER,
        end_marker=RESULTS_SNAPSHOT_END_MARKER,
        new_section=snapshot_block,
    )
    readme_path.write_text(updated_content, encoding="utf-8")
    return readme_path
