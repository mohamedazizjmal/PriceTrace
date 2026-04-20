"""Streamlit dashboard for exploring tracked product prices."""

import sys
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import DB_PATH
from price_tracker.analytics import build_price_trend_insights, detect_price_anomalies
from price_tracker.queries import (
    fetch_audit_events,
    fetch_daily_audit_counts,
    fetch_daily_price_stats,
    fetch_pipeline_runs,
    fetch_price_history,
)


def load_price_history() -> pd.DataFrame:
    """Load raw price history from SQLite for dashboard usage."""
    try:
        return fetch_price_history(DB_PATH)
    except RuntimeError as exc:
        st.error(f"Failed to load data: {exc}")
        return pd.DataFrame()


def load_daily_stats() -> pd.DataFrame:
    """Load daily aggregated price statistics from SQLite."""
    try:
        return fetch_daily_price_stats(DB_PATH)
    except RuntimeError as exc:
        st.error(f"Failed to load daily statistics: {exc}")
        return pd.DataFrame()


def load_audit_events() -> pd.DataFrame:
    """Load audit event details from SQLite."""
    try:
        return fetch_audit_events(DB_PATH)
    except RuntimeError as exc:
        st.error(f"Failed to load audit events: {exc}")
        return pd.DataFrame()


def load_daily_audit_counts() -> pd.DataFrame:
    """Load daily warning and error counts from SQLite."""
    try:
        return fetch_daily_audit_counts(DB_PATH)
    except RuntimeError as exc:
        st.error(f"Failed to load daily audit counts: {exc}")
        return pd.DataFrame()


def load_pipeline_runs() -> pd.DataFrame:
    """Load per-run pipeline summaries from SQLite."""
    try:
        return fetch_pipeline_runs(DB_PATH)
    except RuntimeError as exc:
        st.error(f"Failed to load pipeline runs: {exc}")
        return pd.DataFrame()


def describe_change_direction(absolute_change: float) -> str:
    """Return a readable direction label for price deltas."""
    if pd.isna(absolute_change):
        return "UNCHANGED"

    if absolute_change > 0:
        return "UP"
    if absolute_change < 0:
        return "DOWN"
    return "UNCHANGED"


def apply_dashboard_theme() -> None:
    """Apply PriceTrace visual language to the Streamlit dashboard."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Sora:wght@300;400;500;600&display=swap');

        :root {
            --bg: #0d0f14;
            --surface: #141720;
            --surface2: #1c2030;
            --border: rgba(255,255,255,0.07);
            --border2: rgba(255,255,255,0.12);
            --text: #e8eaf0;
            --muted: #7a8099;
            --dim: #4a5068;
            --amber: #f0a030;
            --amber2: #fac060;
            --teal: #2dd4bf;
            --red: #f87171;
            --green: #4ade80;
            --blue: #60a5fa;
            --purple: #a78bfa;
        }

        .stApp {
            background: var(--bg);
            color: var(--text);
            font-family: 'Sora', sans-serif;
            font-size: 13px;
        }

        .main .block-container {
            padding-top: 1.4rem;
            padding-bottom: 3rem;
            max-width: 1380px;
        }

        h1, h2, h3, h4 {
            font-family: 'Sora', sans-serif;
            letter-spacing: 0.02em;
            color: var(--text);
        }

        .hero-banner {
            border: 1px solid var(--border);
            background: var(--surface);
            padding: 1rem 1.1rem;
            border-radius: 10px;
            margin: 0.6rem 0 1rem 0;
        }

        .hero-title {
            margin: 0;
            font-size: 1rem;
            font-weight: 700;
            color: var(--text);
        }

        .hero-sub {
            margin: 0.35rem 0 0 0;
            color: var(--muted);
            font-size: 0.75rem;
            font-family: 'DM Mono', monospace;
        }

        .section-header-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin: 0.35rem 0 0.55rem 0;
        }

        .section-title {
            margin: 0;
            color: var(--text);
            font-size: 0.85rem;
            font-weight: 600;
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .section-dot {
            width: 5px;
            height: 5px;
            border-radius: 50%;
            background: var(--amber);
            display: inline-block;
        }

        .section-meta {
            color: var(--dim);
            font-size: 0.68rem;
            font-family: 'DM Mono', monospace;
            letter-spacing: 0.03em;
        }

        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.7rem;
            margin-bottom: 0.9rem;
        }

        .kpi-card {
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 0.85rem;
            position: relative;
        }

        .kpi-card::before {
            content: "";
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            height: 2px;
            border-radius: 10px 10px 0 0;
        }

        .kpi-amber::before { background: var(--amber); }
        .kpi-teal::before { background: var(--teal); }
        .kpi-green::before { background: var(--green); }
        .kpi-red::before { background: var(--red); }

        .kpi-label {
            font-size: 0.62rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--dim);
            margin-bottom: 0.42rem;
        }

        .kpi-value {
            font-size: 1.35rem;
            font-weight: 600;
            color: var(--text);
            font-family: 'DM Mono', monospace;
        }

        .kpi-sub {
            margin-top: 0.35rem;
            color: var(--muted);
            font-size: 0.68rem;
        }

        .filter-summary {
            border: 1px solid rgba(240,160,48,0.25);
            background: rgba(240,160,48,0.08);
            padding: 0.7rem 0.85rem;
            border-radius: 8px;
            margin: 0.45rem 0 0.9rem 0;
        }

        .filter-summary-title {
            margin: 0;
            font-size: 0.63rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--amber2);
        }

        .filter-summary-body {
            margin: 0.2rem 0 0 0;
            font-size: 0.73rem;
            color: var(--muted);
            font-family: 'DM Mono', monospace;
        }

        [data-testid="stSidebar"] {
            background: var(--surface);
            border-right: 1px solid var(--border);
        }

        [data-testid="stSidebar"] * {
            color: var(--text);
        }

        .sidebar-brand {
            border: 1px solid var(--border);
            background: var(--surface2);
            border-radius: 8px;
            padding: 0.62rem 0.7rem;
            margin-bottom: 0.8rem;
        }

        .sb-title {
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.1em;
            color: var(--text);
            font-weight: 600;
        }

        .sb-sub {
            margin-top: 0.2rem;
            color: var(--muted);
            font-size: 0.64rem;
            font-family: 'DM Mono', monospace;
        }

        .sb-status {
            margin-top: 0.48rem;
            color: var(--green);
            font-size: 0.64rem;
            font-family: 'DM Mono', monospace;
        }

        [data-testid="stDataFrame"],
        [data-testid="stPlotlyChart"] {
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 0.3rem;
        }

        [data-testid="stMetric"] {
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 0.55rem 0.72rem;
        }

        [data-testid="stMetricLabel"] {
            font-size: 0.62rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--dim);
        }

        [data-testid="stMetricValue"] {
            font-family: 'DM Mono', monospace;
            color: var(--text);
        }

        div[data-baseweb="select"] > div,
        .stDateInput > div > div,
        .stTextInput > div > div > input {
            background: var(--surface2) !important;
            border-color: var(--border2) !important;
            color: var(--text) !important;
            border-radius: 6px !important;
        }

        @media (max-width: 1100px) {
            .kpi-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_plotly_figure(figure: go.Figure) -> None:
    """Apply consistent chart styling for readability and visual identity."""
    figure.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Sora, sans-serif", "size": 13},
        title={"font": {"family": "Sora, sans-serif", "size": 19}},
        colorway=["#f0a030", "#2dd4bf", "#60a5fa", "#a78bfa", "#4ade80", "#f87171"],
        hoverlabel={"bgcolor": "#1c2030", "font": {"family": "Sora, sans-serif"}},
        legend={
            "bgcolor": "rgba(0,0,0,0)",
            "bordercolor": "rgba(255,255,255,0.15)",
            "borderwidth": 1,
        },
    )
    figure.update_xaxes(
        showgrid=True,
        gridcolor="rgba(255,255,255,0.04)",
        zerolinecolor="rgba(255,255,255,0.04)",
        tickfont={"color": "#4a5068"},
        title_font={"color": "#7a8099"},
    )
    figure.update_yaxes(
        showgrid=True,
        gridcolor="rgba(255,255,255,0.04)",
        zerolinecolor="rgba(255,255,255,0.04)",
        tickfont={"color": "#4a5068"},
        title_font={"color": "#7a8099"},
    )


def parse_date_range(
    selected_date_range: date | tuple[date, date] | list[date],
    min_date: date,
    max_date: date,
) -> tuple[date, date]:
    """Normalize Streamlit date_input output into a safe (start_date, end_date) tuple."""
    if isinstance(selected_date_range, tuple) and len(selected_date_range) == 2:
        start_date, end_date = selected_date_range
    elif isinstance(selected_date_range, list) and len(selected_date_range) == 2:
        start_date, end_date = selected_date_range[0], selected_date_range[1]
    elif isinstance(selected_date_range, date):
        start_date = selected_date_range
        end_date = selected_date_range
    else:
        start_date, end_date = min_date, max_date

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    return start_date, end_date


def main() -> None:
    """Render the Streamlit dashboard layout and charts."""
    st.set_page_config(page_title="PriceTrace Dashboard", layout="wide")
    apply_dashboard_theme()

    st.markdown(
        """
        <div class="hero-banner">
            <p class="hero-title">PriceTrace - E-commerce Price Tracker Dashboard</p>
            <p class="hero-sub">Live monitoring · shoprootscience.com</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.title("PriceTrace")
    st.caption("Analyze historical price movements, anomalies, scraper health, and pipeline reliability.")

    history_data: pd.DataFrame = load_price_history()
    daily_stats: pd.DataFrame = load_daily_stats()
    audit_events: pd.DataFrame = load_audit_events()
    daily_audit_counts: pd.DataFrame = load_daily_audit_counts()
    pipeline_runs: pd.DataFrame = load_pipeline_runs()
    if history_data.empty:
        st.info(
            "No data available yet. Run scripts/run_pipeline.py at least once "
            "after configuring real scrape targets."
        )
        return

    st.sidebar.markdown(
        """
        <div class="sidebar-brand">
            <div class="sb-title">PriceTrace</div>
            <div class="sb-sub">shoprootscience.com</div>
            <div class="sb-status">Scraper active</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("### Controls")

    product_options: list[str] = sorted(history_data["product_name"].unique().tolist())
    selected_products: list[str] = st.sidebar.multiselect(
        label="Select products",
        options=product_options,
        default=product_options,
    )

    min_date = history_data["scraped_at"].dt.date.min()
    max_date = history_data["scraped_at"].dt.date.max()

    if min_date == max_date:
        st.sidebar.info(
            "Date filtering is limited right now because your dataset only has "
            "one scrape day. Run the pipeline on additional days to enable "
            "meaningful date-range analysis."
        )

    selected_date_range = st.sidebar.date_input(
        label="Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    start_date, end_date = parse_date_range(
        selected_date_range=selected_date_range,
        min_date=min_date,
        max_date=max_date,
    )

    filtered_data: pd.DataFrame = history_data[
        history_data["product_name"].isin(selected_products)
    ].copy()
    filtered_data = filtered_data[
        (filtered_data["scraped_at"].dt.date >= start_date)
        & (filtered_data["scraped_at"].dt.date <= end_date)
    ]

    filtered_audit_base = audit_events[
        (audit_events["event_time"].dt.date >= start_date)
        & (audit_events["event_time"].dt.date <= end_date)
    ].copy()

    filtered_daily_audit_counts = daily_audit_counts[
        (daily_audit_counts["day"].dt.date >= start_date)
        & (daily_audit_counts["day"].dt.date <= end_date)
    ].copy()

    filtered_pipeline_runs = pipeline_runs[
        (pipeline_runs["started_at"].dt.date >= start_date)
        & (pipeline_runs["started_at"].dt.date <= end_date)
    ].copy()

    selected_count = len(selected_products)
    product_scope_text = (
        f"{selected_count} selected"
        if selected_count < len(product_options)
        else "All products"
    )
    st.markdown(
        (
            "<div class='filter-summary'>"
            "<p class='filter-summary-title'>Filter Summary</p>"
            f"<p class='filter-summary-body'>Products: {product_scope_text} | "
            f"Date Window: {start_date.isoformat()} to {end_date.isoformat()} | "
            f"Rows in Scope: {len(filtered_data)}</p>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )

    if filtered_data.empty:
        st.warning("No rows match the current filter selection.")
        return

    latest_snapshot: pd.DataFrame = (
        filtered_data.sort_values("scraped_at").groupby("product_name").tail(1)
    )
    average_price: float = float(filtered_data["price"].mean())
    min_price: float = float(filtered_data["price"].min())
    max_price: float = float(filtered_data["price"].max())

    st.markdown(
        (
            "<div class='kpi-grid'>"
            "<div class='kpi-card kpi-amber'><div class='kpi-label'>Tracked Products</div>"
            f"<div class='kpi-value'>{int(filtered_data['product_name'].nunique())}</div>"
            "<div class='kpi-sub'>Current filter scope</div></div>"
            "<div class='kpi-card kpi-teal'><div class='kpi-label'>Average Price</div>"
            f"<div class='kpi-value'>${average_price:.2f}</div>"
            "<div class='kpi-sub'>Across selected products</div></div>"
            "<div class='kpi-card kpi-green'><div class='kpi-label'>Minimum Price</div>"
            f"<div class='kpi-value'>${min_price:.2f}</div>"
            "<div class='kpi-sub'>Within date window</div></div>"
            "<div class='kpi-card kpi-red'><div class='kpi-label'>Maximum Price</div>"
            f"<div class='kpi-value'>${max_price:.2f}</div>"
            "<div class='kpi-sub'>Within date window</div></div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )

    st.markdown(
        "<div class='section-header-row'><p class='section-title'><span class='section-dot'></span>Price Trend - Historical</p><span class='section-meta'>daily scrape · selected window</span></div>",
        unsafe_allow_html=True,
    )

    figure = px.line(
        filtered_data,
        x="scraped_at",
        y="price",
        color="product_name",
        markers=True,
        title="Price Trend Over Time",
        labels={"scraped_at": "Timestamp (UTC)", "price": "Price"},
    )
    style_plotly_figure(figure)
    st.plotly_chart(figure, width="stretch")

    if not daily_stats.empty:
        filtered_daily_stats = daily_stats[daily_stats["product_name"].isin(selected_products)].copy()
        filtered_daily_stats = filtered_daily_stats[
            (filtered_daily_stats["day"].dt.date >= start_date)
            & (filtered_daily_stats["day"].dt.date <= end_date)
        ]

        if not filtered_daily_stats.empty:
            daily_figure = px.line(
                filtered_daily_stats,
                x="day",
                y="avg_price",
                color="product_name",
                markers=True,
                title="Daily Average Price",
                labels={"day": "Date (UTC)", "avg_price": "Average Price"},
            )
            style_plotly_figure(daily_figure)
            st.plotly_chart(daily_figure, width="stretch")

            st.markdown(
                "<div class='section-header-row'><p class='section-title'><span class='section-dot'></span>Daily Aggregated Stats</p><span class='section-meta'>min · max · avg</span></div>",
                unsafe_allow_html=True,
            )
            st.dataframe(
                filtered_daily_stats[
                    [
                        "day",
                        "product_name",
                        "currency",
                        "min_price",
                        "max_price",
                        "avg_price",
                        "observations",
                    ]
                ],
                width="stretch",
            )

    st.markdown(
        "<div class='section-header-row'><p class='section-title'><span class='section-dot'></span>Latest Snapshot</p><span class='section-meta'>most recent scrape per product</span></div>",
        unsafe_allow_html=True,
    )
    st.dataframe(
        latest_snapshot[["product_name", "price", "currency", "scraped_at"]],
        width="stretch",
    )

    st.markdown(
        "<div class='section-header-row'><p class='section-title'><span class='section-dot'></span>Price Trend Insights</p><span class='section-meta'>computed per product</span></div>",
        unsafe_allow_html=True,
    )
    trend_insights = build_price_trend_insights(filtered_data)
    if trend_insights.empty:
        st.info("Not enough rows to compute trend insights.")
    else:
        trend_display = trend_insights.copy()
        trend_display["direction"] = trend_display["absolute_change"].apply(
            describe_change_direction
        )

        export_csv: bytes = trend_insights.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download Trend Insights CSV",
            data=export_csv,
            file_name="trend_insights.csv",
            mime="text/csv",
        )

        st.dataframe(
            trend_display[
                [
                    "product_name",
                    "direction",
                    "latest_price",
                    "previous_price",
                    "absolute_change",
                    "percent_change",
                    "change_7d",
                    "percent_change_7d",
                    "price_std",
                    "observations",
                ]
            ],
            width="stretch",
        )

        st.markdown("#### Volatility Alert")
        volatility_threshold: float = st.slider(
            label="Maximum acceptable product volatility (standard deviation)",
            min_value=0.0,
            max_value=1000.0,
            value=10.0,
            step=0.5,
            help=(
                "Products above this threshold are flagged as highly volatile "
                "within the selected date window."
            ),
        )
        high_volatility = trend_insights[
            trend_insights["price_std"] > volatility_threshold
        ].copy()
        if high_volatility.empty:
            st.success("No products exceed the configured volatility threshold.")
        else:
            st.warning(
                f"Volatility alert: {len(high_volatility)} product(s) exceed "
                f"{volatility_threshold:.2f} standard deviation."
            )
            st.dataframe(
                high_volatility[
                    [
                        "product_name",
                        "latest_price",
                        "price_std",
                        "observations",
                    ]
                ],
                width="stretch",
            )

    st.markdown(
        "<div class='section-header-row'><p class='section-title'><span class='section-dot'></span>Potential Price Anomalies</p><span class='section-meta'>z-score threshold</span></div>",
        unsafe_allow_html=True,
    )
    anomaly_threshold: float = st.slider(
        label="Anomaly sensitivity (absolute z-score)",
        min_value=1.5,
        max_value=4.0,
        value=2.0,
        step=0.1,
    )

    anomaly_data = detect_price_anomalies(filtered_data, threshold=anomaly_threshold)
    if anomaly_data.empty:
        st.info(
            "No anomalies detected for the current filter. "
            "At least 5 observations per product are needed."
        )
    else:
        st.dataframe(
            anomaly_data[
                [
                    "product_name",
                    "price",
                    "product_mean",
                    "product_std",
                    "z_score",
                    "scraped_at",
                ]
            ],
            width="stretch",
        )

    st.markdown(
        "<div class='section-header-row'><p class='section-title'><span class='section-dot'></span>Scraper Health</p><span class='section-meta'>warnings + errors over selected window</span></div>",
        unsafe_allow_html=True,
    )
    if not filtered_audit_base.empty:
        warnings_count: int = int((filtered_audit_base["level"] == "WARNING").sum())
        errors_count: int = int((filtered_audit_base["level"] == "ERROR").sum())
        latest_event_time = filtered_audit_base["event_time"].max()

        health_col_1, health_col_2, health_col_3 = st.columns(3)
        health_col_1.metric("Warnings Logged", value=warnings_count)
        health_col_2.metric("Errors Logged", value=errors_count)
        health_col_3.metric("Last Audit Event", value=str(latest_event_time))

        if not filtered_daily_audit_counts.empty:
            daily_health_figure = px.bar(
            filtered_daily_audit_counts,
                x="day",
                y="events_count",
                color="level",
                barmode="group",
                title="Daily Warning and Error Counts",
                labels={"day": "Date (UTC)", "events_count": "Event Count"},
            )
            style_plotly_figure(daily_health_figure)
            st.plotly_chart(daily_health_figure, width="stretch")

        event_type_options = sorted(filtered_audit_base["event_type"].dropna().unique().tolist())
        selected_event_types: list[str] = st.multiselect(
            label="Filter Audit Event Types",
            options=event_type_options,
            default=event_type_options,
        )

        product_url_options = sorted(filtered_audit_base["product_url"].dropna().unique().tolist())
        selected_product_urls: list[str] = st.multiselect(
            label="Filter Audit Product URLs",
            options=product_url_options,
            default=product_url_options,
        )

        filtered_audit_events = filtered_audit_base[
            filtered_audit_base["event_type"].isin(selected_event_types)
        ].copy()
        if selected_product_urls:
            filtered_audit_events = filtered_audit_events[
                filtered_audit_events["product_url"].isin(selected_product_urls)
            ]

        st.dataframe(
            filtered_audit_events[
                ["event_time", "level", "event_type", "product_url", "message"]
            ],
            width="stretch",
        )
    else:
        st.info("No scraper warnings or errors logged yet.")

    st.markdown(
        "<div class='section-header-row'><p class='section-title'><span class='section-dot'></span>Pipeline Run Summary</p><span class='section-meta'>filtered by active date window</span></div>",
        unsafe_allow_html=True,
    )
    if not filtered_pipeline_runs.empty:
        total_runs: int = int(len(filtered_pipeline_runs))
        success_runs: int = int((filtered_pipeline_runs["status"] == "success").sum())
        success_rate: float = (success_runs / total_runs) * 100 if total_runs else 0.0
        avg_inserted: float = float(filtered_pipeline_runs["successful_inserts"].mean())
        avg_errors_per_run: float = float(filtered_pipeline_runs["error_events"].mean())

        run_col_1, run_col_2, run_col_3 = st.columns(3)
        run_col_1.metric("Total Runs", value=total_runs)
        run_col_2.metric("Success Rate", value=f"{success_rate:.1f}%")
        run_col_3.metric("Avg Inserts/Run", value=f"{avg_inserted:.2f}")

        st.markdown("#### Reliability Alerts")
        alert_col_1, alert_col_2 = st.columns(2)
        success_rate_threshold: float = alert_col_1.slider(
            label="Minimum Success Rate (%)",
            min_value=0.0,
            max_value=100.0,
            value=80.0,
            step=1.0,
        )
        max_avg_error_threshold: float = alert_col_2.slider(
            label="Maximum Avg Errors/Run",
            min_value=0.0,
            max_value=5.0,
            value=1.0,
            step=0.1,
        )

        if success_rate < success_rate_threshold:
            st.warning(
                f"Success rate alert: {success_rate:.1f}% is below "
                f"the configured threshold of {success_rate_threshold:.1f}%."
            )
        else:
            st.success("Success rate is above the configured threshold.")

        if avg_errors_per_run > max_avg_error_threshold:
            st.warning(
                f"Error-rate alert: average errors/run is {avg_errors_per_run:.2f}, "
                f"above the configured threshold of {max_avg_error_threshold:.2f}."
            )
        else:
            st.success("Average errors/run is within the configured threshold.")

        run_chart = px.bar(
            filtered_pipeline_runs,
            x="started_at",
            y=["successful_inserts", "warning_events", "error_events"],
            title="Run Output and Event Counts",
            barmode="group",
            labels={"started_at": "Run Start (UTC)", "value": "Count"},
        )
        style_plotly_figure(run_chart)
        st.plotly_chart(run_chart, width="stretch")

        st.dataframe(
            filtered_pipeline_runs[
                [
                    "started_at",
                    "finished_at",
                    "status",
                    "total_targets",
                    "successful_inserts",
                    "warning_events",
                    "error_events",
                ]
            ],
            width="stretch",
        )
    else:
        st.info("No pipeline run summaries available yet.")


if __name__ == "__main__":
    main()
