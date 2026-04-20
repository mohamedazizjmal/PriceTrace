"""Final-mile completion checks for portfolio handoff readiness."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PLACEHOLDER_DOMAINS: set[str] = {"example.com", "www.example.com"}


def evaluate_final_mile_checklist(
    targets_path: Path,
    processed_dir: Path,
    screenshots_dir: Path,
    required_screenshot_count: int = 2,
) -> dict[str, Any]:
    """Evaluate whether the project is fully ready for final portfolio handoff.

    Args:
        targets_path: JSON targets configuration path.
        processed_dir: Directory where generated artifacts are stored.
        screenshots_dir: Directory expected to contain dashboard screenshots.
        required_screenshot_count: Minimum screenshots required for README/CV evidence.

    Returns:
        Structured result with per-check status, missing items, and overall pass/fail.
    """
    checks: list[dict[str, Any]] = []

    targets_check = _check_targets_configuration(targets_path)
    checks.append(targets_check)

    artifacts_check = _check_processed_artifacts(processed_dir)
    checks.append(artifacts_check)

    screenshots_check = _check_screenshots(screenshots_dir, required_screenshot_count)
    checks.append(screenshots_check)

    missing_items: list[str] = []
    for check in checks:
        if check["pass"]:
            continue
        for detail in check["details"]:
            missing_items.append(f"{check['name']}: {detail}")

    return {
        "overall_pass": all(bool(check["pass"]) for check in checks),
        "checks": checks,
        "missing_items": missing_items,
    }


def _check_targets_configuration(targets_path: Path) -> dict[str, Any]:
    """Validate targets file existence and ensure URLs are not placeholders."""
    if not targets_path.exists():
        return {
            "name": "targets_configuration",
            "pass": False,
            "details": [f"Targets file not found at {targets_path}"],
        }

    try:
        payload = json.loads(targets_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {
            "name": "targets_configuration",
            "pass": False,
            "details": [f"Invalid JSON in targets file: {exc}"],
        }

    if not isinstance(payload, list) or not payload:
        return {
            "name": "targets_configuration",
            "pass": False,
            "details": ["Targets file must contain at least one target object."],
        }

    placeholder_urls: list[str] = []
    for target in payload:
        if not isinstance(target, dict):
            placeholder_urls.append("<non-object-target>")
            continue

        product_url = str(target.get("product_url", "")).strip()
        if not product_url:
            placeholder_urls.append("<missing-product-url>")
            continue

        domain = product_url.split("//")[-1].split("/")[0].lower()
        if domain in PLACEHOLDER_DOMAINS:
            placeholder_urls.append(product_url)

    if placeholder_urls:
        return {
            "name": "targets_configuration",
            "pass": False,
            "details": [
                "Replace placeholder URLs before production scraping: "
                + ", ".join(placeholder_urls)
            ],
        }

    return {
        "name": "targets_configuration",
        "pass": True,
        "details": [f"Targets file is valid with {len(payload)} configured targets."],
    }


def _check_processed_artifacts(processed_dir: Path) -> dict[str, Any]:
    """Ensure recent processed artifacts exist for portfolio evidence."""
    required_patterns: dict[str, str] = {
        "weekly_report": "weekly_price_report_*.csv",
        "project_metrics": "project_metrics_*.json",
        "quality_gates": "quality_gates_*.json",
        "bundle_manifest": "portfolio_bundle_manifest_*.json",
        "executive_summary": "executive_summary_*.md",
    }

    missing: list[str] = []
    found_counts: dict[str, int] = {}
    for artifact_name, pattern in required_patterns.items():
        matches = list(processed_dir.glob(pattern))
        found_counts[artifact_name] = len(matches)
        if not matches:
            missing.append(f"Missing artifact matching pattern: {pattern}")

    if missing:
        return {
            "name": "portfolio_artifacts",
            "pass": False,
            "details": missing,
            "found_counts": found_counts,
        }

    return {
        "name": "portfolio_artifacts",
        "pass": True,
        "details": ["All required portfolio artifact files are present."],
        "found_counts": found_counts,
    }


def _check_screenshots(
    screenshots_dir: Path,
    required_screenshot_count: int,
) -> dict[str, Any]:
    """Check screenshot evidence count for README and CV presentation."""
    screenshot_files = [
        *screenshots_dir.glob("*.png"),
        *screenshots_dir.glob("*.jpg"),
        *screenshots_dir.glob("*.jpeg"),
        *screenshots_dir.glob("*.webp"),
    ]

    screenshot_count = len(screenshot_files)
    if screenshot_count < required_screenshot_count:
        return {
            "name": "dashboard_screenshots",
            "pass": False,
            "details": [
                "Add dashboard screenshots "
                f"({screenshot_count}/{required_screenshot_count} found)."
            ],
            "screenshot_count": screenshot_count,
        }

    return {
        "name": "dashboard_screenshots",
        "pass": True,
        "details": [
            "Dashboard screenshot evidence is complete "
            f"({screenshot_count}/{required_screenshot_count})."
        ],
        "screenshot_count": screenshot_count,
    }
