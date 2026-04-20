"""Data models for scraped product records."""

from dataclasses import dataclass


@dataclass(slots=True)
class ProductRecord:
    """Single scraped product snapshot.

    Attributes:
        product_url: Product page URL.
        product_name: Display name of the product.
        price: Parsed numeric price.
        currency: Currency code or symbol.
        scraped_at: UTC timestamp string in ISO 8601 format.
    """

    product_url: str
    product_name: str
    price: float
    currency: str
    scraped_at: str
