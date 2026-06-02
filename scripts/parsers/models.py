"""Canonical affiliate offer model."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any


@dataclass
class AffiliateOffer:
    product_name: str
    affiliate_url: str
    store_name: str
    ean: str | None = None
    mpn: str | None = None
    brand: str | None = None
    price: Decimal | None = None
    currency: str = "EUR"
    category: str | None = None
    in_stock: bool | None = None
    network: str = ""
    feed_id: str | None = None
    source_file: str = ""

    def to_db_row(self) -> dict[str, Any]:
        return {
            "product_name": self.product_name,
            "ean": self.ean,
            "mpn": self.mpn,
            "brand": self.brand,
            "price": self.price,
            "currency": self.currency,
            "affiliate_url": self.affiliate_url,
            "store_name": self.store_name,
            "category": self.category,
            "in_stock": self.in_stock,
            "network": self.network,
            "feed_id": self.feed_id,
            "source_file": self.source_file,
        }
