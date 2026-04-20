"""Statistical analytics helpers for price history data."""

from __future__ import annotations

import pandas as pd


def detect_price_anomalies(dataframe: pd.DataFrame, threshold: float = 2.0) -> pd.DataFrame:
    """Detect unusual prices using product-level z-scores.

    Args:
        dataframe: Filtered historical price data.
        threshold: Absolute z-score threshold used to flag anomalies.

    Returns:
        DataFrame containing rows flagged as potential anomalies.
    """
    if dataframe.empty:
        return pd.DataFrame()

    metrics = dataframe.groupby("product_name")["price"].agg(["mean", "std", "count"])
    metrics = metrics.rename(
        columns={
            "mean": "product_mean",
            "std": "product_std",
            "count": "product_count",
        }
    )

    merged = dataframe.merge(metrics, how="left", left_on="product_name", right_index=True)
    valid_std_mask = (merged["product_std"].notna()) & (merged["product_std"] > 0)
    enough_data_mask = merged["product_count"] >= 5
    usable_mask = valid_std_mask & enough_data_mask

    merged["z_score"] = 0.0
    merged.loc[usable_mask, "z_score"] = (
        (merged.loc[usable_mask, "price"] - merged.loc[usable_mask, "product_mean"])
        / merged.loc[usable_mask, "product_std"]
    )

    anomalies = merged[merged["z_score"].abs() >= threshold].copy()
    if anomalies.empty:
        return anomalies

    return anomalies.sort_values("z_score", key=lambda series: series.abs(), ascending=False)


def build_price_trend_insights(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Build per-product trend metrics from historical prices.

    Args:
        dataframe: Filtered historical price data with product_name, price, and scraped_at.

    Returns:
        DataFrame with one row per product including latest price, short-term changes,
        and simple volatility metrics.
    """
    output_columns: list[str] = [
        "product_name",
        "latest_price",
        "previous_price",
        "absolute_change",
        "percent_change",
        "change_7d",
        "percent_change_7d",
        "price_std",
        "observations",
        "first_seen",
        "last_seen",
    ]
    if dataframe.empty:
        return pd.DataFrame(columns=output_columns)

    working = dataframe.copy()
    working["scraped_at"] = pd.to_datetime(working["scraped_at"], utc=True)
    working = working.sort_values(["product_name", "scraped_at"])

    insight_rows: list[dict[str, object]] = []
    for product_name, product_rows in working.groupby("product_name"):
        latest_row = product_rows.iloc[-1]
        latest_price: float = float(latest_row["price"])
        last_seen = latest_row["scraped_at"]
        first_seen = product_rows.iloc[0]["scraped_at"]
        observations: int = int(len(product_rows))

        previous_price: float | None
        absolute_change: float | None
        percent_change: float | None
        if observations >= 2:
            previous_price = float(product_rows.iloc[-2]["price"])
            absolute_change = latest_price - previous_price
            percent_change = (
                (absolute_change / previous_price) * 100.0
                if previous_price != 0
                else None
            )
        else:
            previous_price = None
            absolute_change = None
            percent_change = None

        seven_day_start = last_seen - pd.Timedelta(days=7)
        recent_rows = product_rows[product_rows["scraped_at"] >= seven_day_start]
        baseline_7d: float = float(recent_rows.iloc[0]["price"])
        change_7d: float = latest_price - baseline_7d
        percent_change_7d: float | None = (
            (change_7d / baseline_7d) * 100.0 if baseline_7d != 0 else None
        )

        price_std: float = float(product_rows["price"].std(ddof=0))
        insight_rows.append(
            {
                "product_name": product_name,
                "latest_price": latest_price,
                "previous_price": previous_price,
                "absolute_change": absolute_change,
                "percent_change": percent_change,
                "change_7d": change_7d,
                "percent_change_7d": percent_change_7d,
                "price_std": price_std,
                "observations": observations,
                "first_seen": first_seen,
                "last_seen": last_seen,
            }
        )

    insights = pd.DataFrame(insight_rows)
    # Build an explicit numeric key to avoid pandas key-mapping edge cases with None values.
    insights["_absolute_change_sort_key"] = pd.to_numeric(
        insights["absolute_change"],
        errors="coerce",
    ).abs()
    insights = insights.sort_values(
        "_absolute_change_sort_key",
        ascending=False,
        na_position="last",
    )
    return insights.drop(columns=["_absolute_change_sort_key"])
