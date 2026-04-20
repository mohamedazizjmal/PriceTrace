"""Operational orchestration helpers for production-like project cycles."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from price_tracker.backup import create_database_backup, restore_database_backup
from price_tracker.maintenance import purge_old_data
from price_tracker.presentation import update_readme_results_snapshot
from price_tracker.reporting import export_executive_summary_markdown, export_portfolio_bundle


def run_ops_cycle(
    db_path: Path,
    output_dir: Path,
    readme_path: Path | None = None,
    keep_days: int = 90,
    run_cleanup: bool = True,
    update_readme: bool = True,
    rollback_on_failure: bool = True,
    min_success_rate: float = 80.0,
    max_avg_errors_per_run: float = 1.0,
    min_runs: int = 5,
    max_age_hours: float = 26.0,
    min_records: int = 1,
) -> dict[str, Any]:
    """Run backup, maintenance, reporting, and optional README update as one cycle.

    Args:
        db_path: SQLite database path.
        output_dir: Directory for generated artifacts.
        readme_path: Optional README path for snapshot refresh.
        keep_days: Retention window used when cleanup runs.
        run_cleanup: Whether to execute retention cleanup.
        update_readme: Whether to refresh README snapshot markers.
        rollback_on_failure: Whether to restore backup if a later step fails.
        min_success_rate: Reliability threshold for quality gates.
        max_avg_errors_per_run: Reliability threshold for quality gates.
        min_runs: Minimum run threshold for quality gates.
        max_age_hours: Freshness threshold for quality gates.
        min_records: Minimum record threshold for quality gates.

    Returns:
        Dictionary with per-step outcomes and final status.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    backup_dir = output_dir / "backups"

    cycle_result: dict[str, Any] = {
        "success": False,
        "error": None,
        "backup_path": None,
        "cleanup": None,
        "bundle": None,
        "executive_summary_path": None,
        "readme_updated": False,
        "rollback_applied": False,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    backup_path = create_database_backup(db_path=db_path, backup_dir=backup_dir)
    cycle_result["backup_path"] = str(backup_path)

    try:
        if run_cleanup:
            cleanup_summary = purge_old_data(
                db_path=db_path,
                keep_days=keep_days,
                vacuum=True,
            )
            cycle_result["cleanup"] = cleanup_summary

        bundle_manifest = export_portfolio_bundle(
            db_path=db_path,
            output_dir=output_dir,
            min_success_rate=min_success_rate,
            max_avg_errors_per_run=max_avg_errors_per_run,
            min_runs=min_runs,
            max_age_hours=max_age_hours,
            min_records=min_records,
        )
        cycle_result["bundle"] = bundle_manifest

        summary_path = output_dir / (
            "ops_executive_summary_"
            + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            + ".md"
        )
        export_executive_summary_markdown(
            db_path=db_path,
            output_path=summary_path,
            min_success_rate=min_success_rate,
            max_avg_errors_per_run=max_avg_errors_per_run,
            min_runs=min_runs,
            max_age_hours=max_age_hours,
            min_records=min_records,
        )
        cycle_result["executive_summary_path"] = str(summary_path)

        if update_readme:
            if readme_path is None:
                raise ValueError("readme_path is required when update_readme=True")
            update_readme_results_snapshot(
                db_path=db_path,
                readme_path=readme_path,
                min_success_rate=min_success_rate,
                max_avg_errors_per_run=max_avg_errors_per_run,
                min_runs=min_runs,
                max_age_hours=max_age_hours,
                min_records=min_records,
            )
            cycle_result["readme_updated"] = True

        cycle_result["success"] = True
        return cycle_result
    except Exception as exc:  # pylint: disable=broad-exception-caught
        cycle_result["error"] = str(exc)
        if rollback_on_failure:
            restore_database_backup(backup_path=backup_path, db_path=db_path)
            cycle_result["rollback_applied"] = True
        return cycle_result
