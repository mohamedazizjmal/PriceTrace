"""CLI helper to add a WooCommerce target preset to targets JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from price_tracker.config import SCRAPE_TARGETS_PATH
from price_tracker.scraper import PriceLocale, ScrapeTarget
from price_tracker.targets import validate_scrape_targets
from price_tracker.woocommerce import build_woocommerce_target


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for adding a WooCommerce target."""
    parser = argparse.ArgumentParser(
        description="Add a WooCommerce target preset to scrape_targets.json."
    )
    parser.add_argument("--product-url", required=True)
    parser.add_argument("--currency", default="USD")
    parser.add_argument(
        "--price-locale",
        choices=["auto", "en_US", "fr_FR"],
        default="auto",
    )
    parser.add_argument("--targets-path", type=Path, default=SCRAPE_TARGETS_PATH)
    parser.add_argument(
        "--replace-existing",
        action="store_true",
        help="Replace target if the same product URL already exists.",
    )
    return parser.parse_args(argv)


def _target_to_dict(target: ScrapeTarget) -> dict[str, Any]:
    """Convert ScrapeTarget into JSON-serializable dictionary."""
    return {
        "product_url": target.product_url,
        "title_selector": target.title_selector,
        "price_selector": target.price_selector,
        "title_fallback_selectors": list(target.title_fallback_selectors),
        "price_fallback_selectors": list(target.price_fallback_selectors),
        "currency": target.currency,
        "price_locale": target.price_locale,
    }


def _dict_to_target(item: dict[str, Any]) -> ScrapeTarget:
    """Convert target dictionary into ScrapeTarget for validation."""
    return ScrapeTarget(
        product_url=str(item["product_url"]),
        title_selector=str(item["title_selector"]),
        price_selector=str(item["price_selector"]),
        title_fallback_selectors=tuple(item.get("title_fallback_selectors", [])),
        price_fallback_selectors=tuple(item.get("price_fallback_selectors", [])),
        currency=str(item.get("currency", "USD")),
        price_locale=str(item.get("price_locale", "auto")),
    )


def _load_targets_json(path: Path) -> list[dict[str, Any]]:
    """Load existing targets file or return empty list when missing."""
    if not path.exists():
        return []

    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("Targets JSON must be a list of objects.")
    if not all(isinstance(item, dict) for item in payload):
        raise ValueError("Targets JSON entries must be objects.")

    return list(payload)


def main(argv: list[str] | None = None) -> int:
    """Add one WooCommerce target and print next-step validation command."""
    args = parse_args(argv)

    woo_target = build_woocommerce_target(
        product_url=args.product_url,
        currency=args.currency,
        price_locale=args.price_locale,
    )
    woo_target_dict = _target_to_dict(woo_target)

    targets = _load_targets_json(args.targets_path)
    existing_index = next(
        (index for index, item in enumerate(targets) if item.get("product_url") == args.product_url),
        None,
    )

    if existing_index is None:
        targets.append(woo_target_dict)
    elif args.replace_existing:
        targets[existing_index] = woo_target_dict
    else:
        print(
            "Target already exists for this URL. Use --replace-existing to overwrite.",
            file=sys.stderr,
        )
        return 1

    validate_scrape_targets([_dict_to_target(item) for item in targets])

    args.targets_path.parent.mkdir(parents=True, exist_ok=True)
    args.targets_path.write_text(json.dumps(targets, indent=2), encoding="utf-8")

    print(f"Saved WooCommerce target to {args.targets_path}")
    print("Next step:")
    print(
        "python scripts/validate_targets_live.py --targets-path "
        f"{args.targets_path} --timeout-seconds 15 --json"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
