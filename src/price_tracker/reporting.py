"""Reporting helpers for exporting portfolio-ready pipeline summaries."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from price_tracker.queries import fetch_audit_events, fetch_pipeline_runs, fetch_price_history


def build_weekly_price_report(
    history_data: pd.DataFrame,
    reference_time: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Build per-product weekly report metrics from historical price data.

    Args:
        history_data: Price history dataframe returned by query helpers.
        reference_time: Optional timestamp used as the reporting cutoff.

    Returns:
        DataFrame with one row per product for the trailing 7-day window.
    """
    output_columns: list[str] = [
        "product_name",
        "latest_price",
        "weekly_min_price",
        "weekly_max_price",
        "weekly_avg_price",
        "weekly_change",
        "weekly_change_percent",
        "weekly_price_std",
        "observations",
        "window_start",
        "window_end",
        "last_seen",
    ]
    if history_data.empty:
        return pd.DataFrame(columns=output_columns)

    working = history_data.copy()
    working["scraped_at"] = pd.to_datetime(working["scraped_at"], utc=True)

    if reference_time is None:
        window_end = pd.Timestamp(datetime.now(timezone.utc))
    else:
        window_end = pd.to_datetime(reference_time, utc=True)

    window_start = window_end - pd.Timedelta(days=7)
    weekly_data = working[
        (working["scraped_at"] >= window_start) & (working["scraped_at"] <= window_end)
    ].copy()
    if weekly_data.empty:
        return pd.DataFrame(columns=output_columns)

    weekly_data = weekly_data.sort_values(["product_name", "scraped_at"])
    rows: list[dict[str, object]] = []

    for product_name, product_rows in weekly_data.groupby("product_name"):
        first_price: float = float(product_rows.iloc[0]["price"])
        latest_price: float = float(product_rows.iloc[-1]["price"])
        weekly_change: float = latest_price - first_price
        weekly_change_percent: float | None = (
            (weekly_change / first_price) * 100.0 if first_price != 0 else None
        )

        rows.append(
            {
                "product_name": product_name,
                "latest_price": latest_price,
                "weekly_min_price": float(product_rows["price"].min()),
                "weekly_max_price": float(product_rows["price"].max()),
                "weekly_avg_price": float(product_rows["price"].mean()),
                "weekly_change": weekly_change,
                "weekly_change_percent": weekly_change_percent,
                "weekly_price_std": float(product_rows["price"].std(ddof=0)),
                "observations": int(len(product_rows)),
                "window_start": window_start,
                "window_end": window_end,
                "last_seen": product_rows.iloc[-1]["scraped_at"],
            }
        )

    return pd.DataFrame(rows).sort_values(
        "weekly_change",
        key=lambda series: series.abs(),
        ascending=False,
    )


def export_weekly_price_report(
    db_path: Path,
    output_path: Path,
    reference_time: pd.Timestamp | None = None,
) -> Path:
    """Generate and save a weekly report CSV from the SQLite database.

    Args:
        db_path: SQLite database path.
        output_path: CSV output file path.
        reference_time: Optional timestamp used as the reporting cutoff.

    Returns:
        Output file path where the CSV was written.
    """
    history_data = fetch_price_history(db_path)
    report_data = build_weekly_price_report(
        history_data=history_data,
        reference_time=reference_time,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_data.to_csv(output_path, index=False)
    return output_path


def build_project_metrics(
    history_data: pd.DataFrame,
    audit_events: pd.DataFrame,
    pipeline_runs: pd.DataFrame,
) -> dict[str, Any]:
    """Build project-level KPIs suitable for CV or README reporting.

    Args:
        history_data: Dataframe from fetch_price_history.
        audit_events: Dataframe from fetch_audit_events.
        pipeline_runs: Dataframe from fetch_pipeline_runs.

    Returns:
        Dictionary with aggregated reliability and coverage metrics.
    """
    metrics: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_price_records": int(len(history_data)),
        "tracked_products": 0,
        "latest_scrape_at": None,
        "date_span_days": 0,
        "total_pipeline_runs": int(len(pipeline_runs)),
        "pipeline_success_rate_percent": 0.0,
        "avg_inserts_per_run": 0.0,
        "avg_errors_per_run": 0.0,
        "total_audit_events": int(len(audit_events)),
        "warning_events": 0,
        "error_events": 0,
        "blocked_request_events": 0,
    }

    if not history_data.empty:
        parsed_history = history_data.copy()
        parsed_history["scraped_at"] = pd.to_datetime(parsed_history["scraped_at"], utc=True)
        metrics["tracked_products"] = int(parsed_history["product_name"].nunique())

        latest_scrape_at = parsed_history["scraped_at"].max()
        earliest_scrape_at = parsed_history["scraped_at"].min()
        metrics["latest_scrape_at"] = latest_scrape_at.isoformat()
        metrics["date_span_days"] = int((latest_scrape_at - earliest_scrape_at).days)

    if not pipeline_runs.empty:
        success_runs = int((pipeline_runs["status"] == "success").sum())
        total_runs = int(len(pipeline_runs))
        metrics["pipeline_success_rate_percent"] = round(
            (success_runs / total_runs) * 100.0,
            2,
        )
        metrics["avg_inserts_per_run"] = round(
            float(pipeline_runs["successful_inserts"].mean()),
            2,
        )
        metrics["avg_errors_per_run"] = round(
            float(pipeline_runs["error_events"].mean()),
            2,
        )

    if not audit_events.empty:
        metrics["warning_events"] = int((audit_events["level"] == "WARNING").sum())
        metrics["error_events"] = int((audit_events["level"] == "ERROR").sum())
        metrics["blocked_request_events"] = int(
            (audit_events["event_type"] == "request_blocked").sum()
        )

    return metrics


def export_project_metrics_json(db_path: Path, output_path: Path) -> Path:
    """Generate and save project KPI metrics in JSON format.

    Args:
        db_path: SQLite database path.
        output_path: JSON output file path.

    Returns:
        Output file path where JSON metrics were written.
    """
    history_data = fetch_price_history(db_path)
    audit_events = fetch_audit_events(db_path)
    pipeline_runs = fetch_pipeline_runs(db_path)

    metrics = build_project_metrics(
        history_data=history_data,
        audit_events=audit_events,
        pipeline_runs=pipeline_runs,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return output_path


def evaluate_reliability_alerts(
    pipeline_runs: pd.DataFrame,
    min_success_rate: float = 80.0,
    max_avg_errors_per_run: float = 1.0,
    min_runs: int = 5,
) -> dict[str, Any]:
    """Evaluate reliability thresholds against pipeline run history.

    Args:
        pipeline_runs: Dataframe from fetch_pipeline_runs.
        min_success_rate: Minimum allowed success rate percentage.
        max_avg_errors_per_run: Maximum allowed average errors per run.
        min_runs: Minimum number of runs required for strict evaluation.

    Returns:
        Dictionary with summary stats, pass/fail status, and reasons.
    """
    total_runs: int = int(len(pipeline_runs))
    success_rate: float = 0.0
    avg_errors_per_run: float = 0.0

    if not pipeline_runs.empty:
        success_runs: int = int((pipeline_runs["status"] == "success").sum())
        success_rate = (success_runs / total_runs) * 100.0 if total_runs else 0.0
        avg_errors_per_run = float(pipeline_runs["error_events"].mean())

    pass_status: bool = True
    reasons: list[str] = []

    if total_runs < min_runs:
        pass_status = False
        reasons.append(
            f"Insufficient runs for evaluation: {total_runs} < required minimum {min_runs}."
        )

    if success_rate < min_success_rate:
        pass_status = False
        reasons.append(
            f"Success rate {success_rate:.2f}% is below threshold {min_success_rate:.2f}%."
        )

    if avg_errors_per_run > max_avg_errors_per_run:
        pass_status = False
        reasons.append(
            "Average errors/run "
            f"{avg_errors_per_run:.2f} exceeds threshold {max_avg_errors_per_run:.2f}."
        )

    return {
        "pass": pass_status,
        "total_runs": total_runs,
        "success_rate_percent": round(success_rate, 2),
        "avg_errors_per_run": round(avg_errors_per_run, 2),
        "min_success_rate_threshold": min_success_rate,
        "max_avg_errors_threshold": max_avg_errors_per_run,
        "min_runs_threshold": min_runs,
        "reasons": reasons,
    }


def evaluate_data_freshness(
    history_data: pd.DataFrame,
    max_age_hours: float = 26.0,
    min_records: int = 1,
    reference_time: pd.Timestamp | None = None,
) -> dict[str, Any]:
    """Evaluate whether the latest scraped data is fresh enough.

    Args:
        history_data: Dataframe from fetch_price_history.
        max_age_hours: Maximum allowed age of the latest scrape.
        min_records: Minimum number of records required.
        reference_time: Optional reference timestamp for deterministic checks.

    Returns:
        Dictionary with pass/fail status, freshness metrics, and reasons.
    """
    now_utc = (
        pd.Timestamp(datetime.now(timezone.utc))
        if reference_time is None
        else pd.to_datetime(reference_time, utc=True)
    )
    total_records: int = int(len(history_data))
    reasons: list[str] = []

    latest_scrape_at_iso: str | None = None
    data_age_hours: float | None = None
    pass_status: bool = True

    if total_records < min_records:
        pass_status = False
        reasons.append(
            f"Insufficient records: {total_records} < required minimum {min_records}."
        )

    if total_records > 0:
        parsed_history = history_data.copy()
        parsed_history["scraped_at"] = pd.to_datetime(parsed_history["scraped_at"], utc=True)
        latest_scrape_at = parsed_history["scraped_at"].max()
        latest_scrape_at_iso = latest_scrape_at.isoformat()

        data_age_hours = (now_utc - latest_scrape_at).total_seconds() / 3600.0
        if data_age_hours > max_age_hours:
            pass_status = False
            reasons.append(
                "Latest scrape age "
                f"{data_age_hours:.2f}h exceeds threshold {max_age_hours:.2f}h."
            )
    else:
        pass_status = False
        reasons.append("No price history records found.")

    return {
        "pass": pass_status,
        "total_records": total_records,
        "latest_scrape_at": latest_scrape_at_iso,
        "data_age_hours": round(data_age_hours, 2) if data_age_hours is not None else None,
        "max_age_hours_threshold": max_age_hours,
        "min_records_threshold": min_records,
        "reference_time": now_utc.isoformat(),
        "reasons": reasons,
    }


def evaluate_quality_gates(
    history_data: pd.DataFrame,
    pipeline_runs: pd.DataFrame,
    min_success_rate: float = 80.0,
    max_avg_errors_per_run: float = 1.0,
    min_runs: int = 5,
    max_age_hours: float = 26.0,
    min_records: int = 1,
    reference_time: pd.Timestamp | None = None,
) -> dict[str, Any]:
    """Evaluate reliability and freshness gates as one combined quality result.

    Args:
        history_data: Dataframe from fetch_price_history.
        pipeline_runs: Dataframe from fetch_pipeline_runs.
        min_success_rate: Minimum allowed success rate percentage.
        max_avg_errors_per_run: Maximum allowed average errors per run.
        min_runs: Minimum number of runs required for strict reliability evaluation.
        max_age_hours: Maximum allowed age of the latest scrape.
        min_records: Minimum number of history records required.
        reference_time: Optional reference timestamp for deterministic checks.

    Returns:
        Dictionary with combined pass/fail status and component details.
    """
    reliability = evaluate_reliability_alerts(
        pipeline_runs=pipeline_runs,
        min_success_rate=min_success_rate,
        max_avg_errors_per_run=max_avg_errors_per_run,
        min_runs=min_runs,
    )
    freshness = evaluate_data_freshness(
        history_data=history_data,
        max_age_hours=max_age_hours,
        min_records=min_records,
        reference_time=reference_time,
    )

    overall_pass: bool = bool(reliability["pass"] and freshness["pass"])
    failure_reasons: list[str] = []
    if not reliability["pass"]:
        failure_reasons.extend(
            [f"reliability: {reason}" for reason in reliability["reasons"]]
        )
    if not freshness["pass"]:
        failure_reasons.extend([f"freshness: {reason}" for reason in freshness["reasons"]])

    return {
        "pass": overall_pass,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "reliability": reliability,
        "freshness": freshness,
        "failure_reasons": failure_reasons,
    }


def export_quality_gates_json(
    db_path: Path,
    output_path: Path,
    min_success_rate: float = 80.0,
    max_avg_errors_per_run: float = 1.0,
    min_runs: int = 5,
    max_age_hours: float = 26.0,
    min_records: int = 1,
    reference_time: pd.Timestamp | None = None,
) -> Path:
    """Evaluate and export combined quality gate results in JSON format.

    Args:
        db_path: SQLite database path.
        output_path: JSON output file path.
        min_success_rate: Reliability threshold for success rate.
        max_avg_errors_per_run: Reliability threshold for average errors.
        min_runs: Minimum run count threshold for reliability.
        max_age_hours: Freshness threshold for latest scrape age.
        min_records: Freshness threshold for minimum record count.
        reference_time: Optional reference timestamp for deterministic checks.

    Returns:
        Output file path where JSON gates were written.
    """
    history_data = fetch_price_history(db_path)
    pipeline_runs = fetch_pipeline_runs(db_path)
    quality_result = evaluate_quality_gates(
        history_data=history_data,
        pipeline_runs=pipeline_runs,
        min_success_rate=min_success_rate,
        max_avg_errors_per_run=max_avg_errors_per_run,
        min_runs=min_runs,
        max_age_hours=max_age_hours,
        min_records=min_records,
        reference_time=reference_time,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(quality_result, indent=2), encoding="utf-8")
    return output_path


def export_portfolio_bundle(
    db_path: Path,
    output_dir: Path,
    min_success_rate: float = 80.0,
    max_avg_errors_per_run: float = 1.0,
    min_runs: int = 5,
    max_age_hours: float = 26.0,
    min_records: int = 1,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Export all portfolio artifacts and write a manifest JSON.

    Args:
        db_path: SQLite database path.
        output_dir: Directory where artifact files are written.
        min_success_rate: Reliability threshold for success rate.
        max_avg_errors_per_run: Reliability threshold for average errors.
        min_runs: Minimum run count threshold for reliability.
        max_age_hours: Freshness threshold for latest scrape age.
        min_records: Freshness threshold for minimum record count.
        timestamp: Optional timestamp suffix used in output filenames.

    Returns:
        Manifest dictionary with output paths and gate status summary.
    """
    timestamp_suffix = (
        timestamp
        if timestamp is not None
        else datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    weekly_csv_path = output_dir / f"weekly_price_report_{timestamp_suffix}.csv"
    metrics_json_path = output_dir / f"project_metrics_{timestamp_suffix}.json"
    gates_json_path = output_dir / f"quality_gates_{timestamp_suffix}.json"
    manifest_json_path = output_dir / f"portfolio_bundle_manifest_{timestamp_suffix}.json"

    export_weekly_price_report(db_path=db_path, output_path=weekly_csv_path)
    export_project_metrics_json(db_path=db_path, output_path=metrics_json_path)
    export_quality_gates_json(
        db_path=db_path,
        output_path=gates_json_path,
        min_success_rate=min_success_rate,
        max_avg_errors_per_run=max_avg_errors_per_run,
        min_runs=min_runs,
        max_age_hours=max_age_hours,
        min_records=min_records,
    )

    quality_payload = json.loads(gates_json_path.read_text(encoding="utf-8"))

    manifest: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "db_path": str(db_path),
        "quality_pass": bool(quality_payload.get("pass", False)),
        "outputs": {
            "weekly_report_csv": str(weekly_csv_path),
            "project_metrics_json": str(metrics_json_path),
            "quality_gates_json": str(gates_json_path),
        },
    }
    manifest_json_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_json_path)
    return manifest


def build_executive_summary_markdown(
    project_metrics: dict[str, Any],
    quality_gates: dict[str, Any],
) -> str:
    """Build a concise markdown executive summary for portfolio reporting.

    Args:
        project_metrics: Output of build_project_metrics.
        quality_gates: Output of evaluate_quality_gates.

    Returns:
        Markdown string summarizing project health and key metrics.
    """
    quality_status = "PASS" if quality_gates["pass"] else "FAIL"

    lines: list[str] = [
        "# E-commerce Price Tracker Executive Summary",
        "",
        f"Generated at (UTC): {project_metrics['generated_at_utc']}",
        "",
        "## Overview",
        f"- Tracked products: {project_metrics['tracked_products']}",
        f"- Total price records: {project_metrics['total_price_records']}",
        f"- Data span (days): {project_metrics['date_span_days']}",
        f"- Latest scrape timestamp: {project_metrics['latest_scrape_at']}",
        "",
        "## Pipeline Reliability",
        f"- Total runs: {project_metrics['total_pipeline_runs']}",
        (
            "- Success rate: "
            f"{project_metrics['pipeline_success_rate_percent']:.2f}%"
        ),
        f"- Avg inserts/run: {project_metrics['avg_inserts_per_run']:.2f}",
        f"- Avg errors/run: {project_metrics['avg_errors_per_run']:.2f}",
        "",
        "## Audit Events",
        f"- Total audit events: {project_metrics['total_audit_events']}",
        f"- Warning events: {project_metrics['warning_events']}",
        f"- Error events: {project_metrics['error_events']}",
        f"- Blocked request events: {project_metrics['blocked_request_events']}",
        "",
        "## Quality Gates",
        f"- Combined gate status: {quality_status}",
        (
            "- Reliability gate status: "
            f"{'PASS' if quality_gates['reliability']['pass'] else 'FAIL'}"
        ),
        (
            "- Freshness gate status: "
            f"{'PASS' if quality_gates['freshness']['pass'] else 'FAIL'}"
        ),
    ]

    if quality_gates["failure_reasons"]:
        lines.append("")
        lines.append("### Gate Failure Reasons")
        for reason in quality_gates["failure_reasons"]:
            lines.append(f"- {reason}")

    return "\n".join(lines) + "\n"


def export_executive_summary_markdown(
    db_path: Path,
    output_path: Path,
    min_success_rate: float = 80.0,
    max_avg_errors_per_run: float = 1.0,
    min_runs: int = 5,
    max_age_hours: float = 26.0,
    min_records: int = 1,
    reference_time: pd.Timestamp | None = None,
) -> Path:
    """Export a markdown executive summary from current database state.

    Args:
        db_path: SQLite database path.
        output_path: Markdown output file path.
        min_success_rate: Reliability threshold for success rate.
        max_avg_errors_per_run: Reliability threshold for average errors.
        min_runs: Minimum run count threshold for reliability.
        max_age_hours: Freshness threshold for latest scrape age.
        min_records: Freshness threshold for minimum record count.
        reference_time: Optional reference timestamp for deterministic freshness checks.

    Returns:
        Output file path where markdown summary was written.
    """
    history_data = fetch_price_history(db_path)
    audit_events = fetch_audit_events(db_path)
    pipeline_runs = fetch_pipeline_runs(db_path)

    project_metrics = build_project_metrics(
        history_data=history_data,
        audit_events=audit_events,
        pipeline_runs=pipeline_runs,
    )
    quality_gates = evaluate_quality_gates(
        history_data=history_data,
        pipeline_runs=pipeline_runs,
        min_success_rate=min_success_rate,
        max_avg_errors_per_run=max_avg_errors_per_run,
        min_runs=min_runs,
        max_age_hours=max_age_hours,
        min_records=min_records,
        reference_time=reference_time,
    )

    markdown_summary = build_executive_summary_markdown(
        project_metrics=project_metrics,
        quality_gates=quality_gates,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown_summary, encoding="utf-8")
    return output_path
