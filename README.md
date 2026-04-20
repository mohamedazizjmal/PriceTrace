# PriceTrace: E-commerce Price Tracker

PriceTrace is an end-to-end data project that tracks real e-commerce prices, stores historical snapshots, and serves analytics through an interactive dashboard.

It is designed as a practical data engineering + analytics portfolio project:
- Real web scraping (WooCommerce-ready)
- Reliable pipelines with quality checks
- SQLite time-series storage
- Streamlit dashboard with trend, anomaly, and health views
- Automated scripts for operations, reporting, and release readiness

## Why This Project Matters

Most beginner projects stop at scraping one page once. PriceTrace goes further:
- Tracks products over time (not one-off scraping)
- Validates reliability (success rate, errors/run, freshness)
- Produces artifacts for reporting and interviews
- Includes tests and CI for reproducibility

## Key Features

- Config-driven scraping targets from JSON
- Retry-aware scraper with resilient selector support
- Locale-aware price parsing and currency marker checks
- Historical storage in SQLite (`price_history`)
- Structured audit logging (`audit_events`) and run summaries (`pipeline_runs`)
- Dashboard filters by product + date window
- Price trend insights and z-score anomaly detection
- Scraper health monitoring (warnings/errors over time)
- Reliability and freshness gates for production-like checks
- Backup, restore, cleanup, and ops-cycle automation

## Tech Stack

- Python 3.12
- requests, beautifulsoup4, pandas, sqlite3
- streamlit, plotly
- pytest
- schedule

## Project Structure

```text
.
├─ app/
│  └─ dashboard.py
├─ data/
│  ├─ processed/
│  ├─ raw/
│  └─ price_tracker.sqlite3
├─ scripts/
├─ src/
│  └─ price_tracker/
└─ tests/
```

## Quick Start

### 1. Create a virtual environment

Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure scrape targets

Edit:
- `data/raw/scrape_targets.json`

### 4. Run one pipeline cycle

```bash
python scripts/run_pipeline.py
```

### 5. Launch dashboard

```bash
streamlit run app/dashboard.py
```

## Core Commands

### Data Collection

```bash
python scripts/run_pipeline.py
python scripts/run_scheduler.py
python scripts/validate_targets_live.py --timeout-seconds 15
```

### Dashboard + Insights

```bash
streamlit run app/dashboard.py
python scripts/export_weekly_report.py
python scripts/export_project_metrics.py
python scripts/export_executive_summary.py
```

### Quality Gates

```bash
python scripts/run_reliability_check.py --min-success-rate 80 --max-avg-errors 1.0 --min-runs 5
python scripts/run_freshness_check.py --max-age-hours 26 --min-records 1
python scripts/run_quality_gates.py --min-success-rate 80 --max-avg-errors 1.0 --min-runs 5 --max-age-hours 26 --min-records 1
```

### Operations

```bash
python scripts/backup_database.py --backup-dir data/processed/backups
python scripts/cleanup_old_data.py --keep-days 90 --vacuum
python scripts/restore_database.py --backup-path data/processed/backups/price_tracker_backup_YYYYMMDD_HHMMSS.sqlite3
python scripts/run_ops_cycle.py --skip-readme-update
```

### Portfolio / Release Automation

```bash
python scripts/export_portfolio_bundle.py
python scripts/run_release_readiness.py
python scripts/run_project_doctor.py --skip-tests --json
python scripts/run_final_mile_checklist.py --json
```

## Dashboard Views

The Streamlit app includes:
- Price Trend (historical by product)
- Daily aggregated stats (min/max/avg)
- Latest snapshot per product
- Trend insights (direction, 7-day delta, volatility)
- Potential anomalies (z-score based)
- Scraper health (warnings/errors + audit event log)
- Pipeline run summary (success rate, inserts, error patterns)

## Data Model

Main SQLite tables:
- `price_history`: raw price snapshots over time
- `audit_events`: structured warning/error/info logs
- `pipeline_runs`: run-level operational metrics

## Testing

Run all tests:

```bash
pytest
```

Current local status in this workspace: **96 tests passing**.

## CI/CD

GitHub Actions workflows are included:
- `.github/workflows/ci.yml`
- `.github/workflows/showcase-artifacts.yml`
- `.github/workflows/project-doctor.yml`

These workflows support automated tests, diagnostics, and artifact generation.

## Results Snapshot

<!-- RESULTS_SNAPSHOT:START -->
Run `python scripts/update_readme_results.py` to refresh this section from live metrics.
<!-- RESULTS_SNAPSHOT:END -->

## Screenshots

Add your dashboard screenshots here for best GitHub presentation:
- `docs/screenshots/dashboard-overview.png`
- `docs/screenshots/trend-insights.png`
- `docs/screenshots/scraper-health.png`

## Ethics and Responsible Scraping

- Respect website Terms of Service and robots.txt
- Scrape publicly accessible pages only
- Avoid private/authenticated content without permission
- Keep request rates polite and avoid abusive traffic

## Roadmap

- Multi-store support (beyond WooCommerce)
- Alerting (email/Slack) on anomalies and failures
- Forecasting module for short-term price trend estimation
- Optional Postgres backend for larger-scale workloads

## Author Notes

This repository is intentionally structured for learning and professional growth in:
- data engineering workflows
- SQL + analytics
- dashboarding
- production-minded reliability practices

If you are reviewing this for an internship or junior role, focus on the pipeline quality checks, operational tooling, and test coverage as signals of engineering maturity.
