"""Integration tests for end-to-end pipeline behavior."""

from pathlib import Path

from price_tracker.pipeline import run_pipeline_once
from price_tracker.queries import fetch_audit_events, fetch_pipeline_runs, fetch_price_history
from price_tracker.scraper import BlockedRequestError, ScrapeTarget


def test_run_pipeline_once_end_to_end_mixed_outcomes(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Persist successful rows and classify blocked/parsing errors in one run."""
    db_path: Path = tmp_path / "integration_mixed.sqlite3"
    targets: list[ScrapeTarget] = [
        ScrapeTarget(
            product_url="https://shop.example/success",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        ),
        ScrapeTarget(
            product_url="https://shop.example/blocked",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        ),
        ScrapeTarget(
            product_url="https://shop.example/parsing",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        ),
    ]

    def fake_fetch_html(product_url: str) -> str:
        if product_url.endswith("/blocked"):
            raise BlockedRequestError("Request blocked for https://shop.example/blocked")
        if product_url.endswith("/parsing"):
            return """
            <html>
                <body>
                    <h1>Broken Product</h1>
                    <span class='other'>N/A</span>
                </body>
            </html>
            """
        return """
        <html>
            <body>
                <h1>Good Product</h1>
                <span class='price'>$99.99</span>
            </body>
        </html>
        """

    monkeypatch.setattr("price_tracker.pipeline.fetch_html", fake_fetch_html)

    inserted_count: int = run_pipeline_once(targets=targets, db_path=db_path)

    assert inserted_count == 1

    history = fetch_price_history(db_path)
    assert len(history) == 1
    assert history.iloc[0]["product_name"] == "Good Product"

    events = fetch_audit_events(db_path)
    assert len(events) == 2
    assert set(events["event_type"].tolist()) == {"request_blocked", "parsing_error"}

    runs = fetch_pipeline_runs(db_path)
    assert len(runs) == 1
    assert runs.iloc[0]["status"] == "completed_with_errors"
    assert int(runs.iloc[0]["total_targets"]) == 3
    assert int(runs.iloc[0]["successful_inserts"]) == 1
    assert int(runs.iloc[0]["error_events"]) == 2


def test_run_pipeline_once_end_to_end_success(tmp_path: Path, monkeypatch) -> None:
    """Mark run status as success when all targets are inserted."""
    db_path: Path = tmp_path / "integration_success.sqlite3"
    targets: list[ScrapeTarget] = [
        ScrapeTarget(
            product_url="https://shop.example/item-a",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        ),
        ScrapeTarget(
            product_url="https://shop.example/item-b",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        ),
    ]

    def fake_fetch_html(_: str) -> str:
        return """
        <html>
            <body>
                <h1>Stable Product</h1>
                <span class='price'>$10.00</span>
            </body>
        </html>
        """

    monkeypatch.setattr("price_tracker.pipeline.fetch_html", fake_fetch_html)

    inserted_count: int = run_pipeline_once(targets=targets, db_path=db_path)

    assert inserted_count == 2

    events = fetch_audit_events(db_path)
    assert events.empty

    runs = fetch_pipeline_runs(db_path)
    assert len(runs) == 1
    assert runs.iloc[0]["status"] == "success"
    assert int(runs.iloc[0]["successful_inserts"]) == 2
    assert int(runs.iloc[0]["error_events"]) == 0


def test_run_pipeline_once_classifies_out_of_stock_as_warning(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Log out-of-stock events as warnings without failing the full run."""
    db_path: Path = tmp_path / "integration_out_of_stock.sqlite3"
    targets: list[ScrapeTarget] = [
        ScrapeTarget(
            product_url="https://shop.example/out-of-stock",
            title_selector="h1",
            price_selector=".price",
            currency="USD",
            price_locale="en_US",
        )
    ]

    def fake_fetch_html(_: str) -> str:
        return """
        <html>
            <body>
                <h1>Limited Product</h1>
                <span class='price'>Out of stock</span>
            </body>
        </html>
        """

    monkeypatch.setattr("price_tracker.pipeline.fetch_html", fake_fetch_html)

    inserted_count: int = run_pipeline_once(targets=targets, db_path=db_path)

    assert inserted_count == 0

    history = fetch_price_history(db_path)
    assert history.empty

    events = fetch_audit_events(db_path)
    assert len(events) == 1
    assert events.iloc[0]["level"] == "WARNING"
    assert events.iloc[0]["event_type"] == "out_of_stock"

    runs = fetch_pipeline_runs(db_path)
    assert len(runs) == 1
    assert runs.iloc[0]["status"] == "success"
    assert int(runs.iloc[0]["warning_events"]) == 1
    assert int(runs.iloc[0]["error_events"]) == 0


def test_run_pipeline_once_skips_unchanged_consecutive_price(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Skip duplicate insert when latest stored snapshot has same price/currency."""
    db_path: Path = tmp_path / "integration_unchanged_skip.sqlite3"
    target = ScrapeTarget(
        product_url="https://shop.example/item-a",
        title_selector="h1",
        price_selector=".price",
        currency="USD",
        price_locale="en_US",
    )

    def fake_fetch_html(_: str) -> str:
        return """
        <html>
            <body>
                <h1>Same Product</h1>
                <span class='price'>$10.00</span>
            </body>
        </html>
        """

    monkeypatch.setattr("price_tracker.pipeline.fetch_html", fake_fetch_html)

    first_insert_count: int = run_pipeline_once(targets=[target], db_path=db_path)
    second_insert_count: int = run_pipeline_once(targets=[target], db_path=db_path)

    assert first_insert_count == 1
    assert second_insert_count == 0

    history = fetch_price_history(db_path)
    assert len(history) == 1

    events = fetch_audit_events(db_path)
    skipped_events = events[events["event_type"] == "unchanged_price_skipped"]
    assert len(skipped_events) == 1
    assert skipped_events.iloc[0]["level"] == "INFO"


def test_run_pipeline_once_inserts_when_price_changes(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Insert new snapshot when price changes compared to latest stored value."""
    db_path: Path = tmp_path / "integration_changed_insert.sqlite3"
    target = ScrapeTarget(
        product_url="https://shop.example/item-b",
        title_selector="h1",
        price_selector=".price",
        currency="USD",
        price_locale="en_US",
    )
    html_responses: list[str] = [
        """
        <html>
            <body>
                <h1>Changing Product</h1>
                <span class='price'>$10.00</span>
            </body>
        </html>
        """,
        """
        <html>
            <body>
                <h1>Changing Product</h1>
                <span class='price'>$12.00</span>
            </body>
        </html>
        """,
    ]

    def fake_fetch_html(_: str) -> str:
        return html_responses.pop(0)

    monkeypatch.setattr("price_tracker.pipeline.fetch_html", fake_fetch_html)

    first_insert_count: int = run_pipeline_once(targets=[target], db_path=db_path)
    second_insert_count: int = run_pipeline_once(targets=[target], db_path=db_path)

    assert first_insert_count == 1
    assert second_insert_count == 1

    history = fetch_price_history(db_path)
    assert len(history) == 2
    assert list(history["price"]) == [10.0, 12.0]