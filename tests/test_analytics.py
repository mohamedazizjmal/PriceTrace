"""Tests for analytics helpers."""

import pandas as pd

from price_tracker.analytics import build_price_trend_insights, detect_price_anomalies


def test_detect_price_anomalies_flags_outlier() -> None:
    """Flag a strong outlier when enough observations exist."""
    dataframe = pd.DataFrame(
        {
            "product_name": ["Item A", "Item A", "Item A", "Item A", "Item A", "Item A"],
            "price": [100.0, 102.0, 98.0, 101.0, 99.0, 140.0],
            "scraped_at": pd.to_datetime(
                [
                    "2026-04-10T10:00:00+00:00",
                    "2026-04-11T10:00:00+00:00",
                    "2026-04-12T10:00:00+00:00",
                    "2026-04-13T10:00:00+00:00",
                    "2026-04-14T10:00:00+00:00",
                    "2026-04-15T10:00:00+00:00",
                ],
                utc=True,
            ),
        }
    )

    anomalies = detect_price_anomalies(dataframe, threshold=2.0)

    assert len(anomalies) == 1
    assert float(anomalies.iloc[0]["price"]) == 140.0


def test_detect_price_anomalies_requires_enough_history() -> None:
    """Return no anomalies when fewer than five observations exist."""
    dataframe = pd.DataFrame(
        {
            "product_name": ["Item B", "Item B", "Item B", "Item B"],
            "price": [10.0, 10.5, 9.8, 50.0],
            "scraped_at": pd.to_datetime(
                [
                    "2026-04-10T10:00:00+00:00",
                    "2026-04-11T10:00:00+00:00",
                    "2026-04-12T10:00:00+00:00",
                    "2026-04-13T10:00:00+00:00",
                ],
                utc=True,
            ),
        }
    )

    anomalies = detect_price_anomalies(dataframe, threshold=2.0)

    assert anomalies.empty


def test_build_price_trend_insights_returns_empty_for_empty_dataframe() -> None:
    """Return an empty insights table when no rows are provided."""
    dataframe = pd.DataFrame(columns=["product_name", "price", "scraped_at"])

    insights = build_price_trend_insights(dataframe)

    assert insights.empty
    assert list(insights.columns) == [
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


def test_build_price_trend_insights_calculates_product_metrics() -> None:
    """Compute latest, delta, and seven-day metrics per product."""
    dataframe = pd.DataFrame(
        {
            "product_name": [
                "Item A",
                "Item A",
                "Item A",
                "Item B",
                "Item B",
            ],
            "price": [100.0, 110.0, 121.0, 50.0, 55.0],
            "scraped_at": pd.to_datetime(
                [
                    "2026-04-10T10:00:00+00:00",
                    "2026-04-15T10:00:00+00:00",
                    "2026-04-17T10:00:00+00:00",
                    "2026-04-12T10:00:00+00:00",
                    "2026-04-17T10:00:00+00:00",
                ],
                utc=True,
            ),
        }
    )

    insights = build_price_trend_insights(dataframe)

    item_a = insights[insights["product_name"] == "Item A"].iloc[0]
    assert float(item_a["latest_price"]) == 121.0
    assert float(item_a["previous_price"]) == 110.0
    assert float(item_a["absolute_change"]) == 11.0
    assert round(float(item_a["percent_change"]), 2) == 10.0
    assert float(item_a["change_7d"]) == 21.0
    assert round(float(item_a["percent_change_7d"]), 2) == 21.0
    assert int(item_a["observations"]) == 3

    item_b = insights[insights["product_name"] == "Item B"].iloc[0]
    assert float(item_b["latest_price"]) == 55.0
    assert float(item_b["previous_price"]) == 50.0
    assert float(item_b["absolute_change"]) == 5.0
    assert round(float(item_b["percent_change"]), 2) == 10.0


def test_build_price_trend_insights_handles_single_observation_rows() -> None:
    """Sort safely when some products have no previous point (absolute_change is None)."""
    dataframe = pd.DataFrame(
        {
            "product_name": ["Item A", "Item A", "Item Single"],
            "price": [100.0, 110.0, 42.0],
            "scraped_at": pd.to_datetime(
                [
                    "2026-04-10T10:00:00+00:00",
                    "2026-04-11T10:00:00+00:00",
                    "2026-04-11T12:00:00+00:00",
                ],
                utc=True,
            ),
        }
    )

    insights = build_price_trend_insights(dataframe)

    assert set(insights["product_name"].tolist()) == {"Item A", "Item Single"}
    single_row = insights[insights["product_name"] == "Item Single"].iloc[0]
    assert pd.isna(single_row["absolute_change"])
