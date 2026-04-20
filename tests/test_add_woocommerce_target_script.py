"""Subprocess tests for add_woocommerce_target CLI script."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def test_add_woocommerce_target_script_writes_target(tmp_path: Path) -> None:
    """Script should append WooCommerce target JSON and return success."""
    project_root = Path(__file__).resolve().parents[1]
    script_path = project_root / "scripts" / "add_woocommerce_target.py"
    targets_path = tmp_path / "scrape_targets.json"

    result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--product-url",
            "https://shop.example.com/product/sample-item",
            "--currency",
            "USD",
            "--price-locale",
            "en_US",
            "--targets-path",
            str(targets_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=project_root,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(targets_path.read_text(encoding="utf-8"))
    assert len(payload) == 1
    assert payload[0]["product_url"] == "https://shop.example.com/product/sample-item"
    assert payload[0]["title_selector"] == "h1.product_title"


def test_add_woocommerce_target_script_blocks_duplicates_without_replace(
    tmp_path: Path,
) -> None:
    """Script should fail on duplicate URL unless replace flag is used."""
    project_root = Path(__file__).resolve().parents[1]
    script_path = project_root / "scripts" / "add_woocommerce_target.py"
    targets_path = tmp_path / "scrape_targets.json"
    targets_path.write_text(
        json.dumps(
            [
                {
                    "product_url": "https://shop.example.com/product/sample-item",
                    "title_selector": "h1",
                    "price_selector": ".price",
                    "title_fallback_selectors": [],
                    "price_fallback_selectors": [],
                    "currency": "USD",
                    "price_locale": "en_US",
                }
            ]
        ),
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--product-url",
            "https://shop.example.com/product/sample-item",
            "--targets-path",
            str(targets_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=project_root,
    )

    assert result.returncode == 1
    assert "Target already exists" in result.stderr
