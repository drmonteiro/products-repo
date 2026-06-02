"""Parser for TradeDoubler JSON product feeds."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.parsers.models import AffiliateOffer
from scripts.parsers.utils import clean_ean, parse_in_stock, parse_price


def _latest_price(offer: dict) -> tuple:
    history = offer.get("priceHistory") or []
    if history:
        price_obj = history[0].get("price") or {}
        value = parse_price(price_obj.get("value"))
        currency = (price_obj.get("currency") or "EUR").strip()
        return value, currency

    for field in offer.get("fields") or []:
        if field.get("name") in ("original price", "sale price") and field.get("value"):
            return parse_price(str(field["value"]).replace(" EUR", "")), "EUR"

    return None, "EUR"


def parse_tradedoubler_json(path: Path) -> list[AffiliateOffer]:
    data = json.loads(path.read_text(encoding="utf-8"))
    products = data.get("products") or []
    offers: list[AffiliateOffer] = []

    for product in products:
        if not isinstance(product, dict):
            continue

        name = (product.get("name") or "").strip()
        identifiers = product.get("identifiers") or {}
        ean = clean_ean(identifiers.get("ean") or identifiers.get("gtin"))
        mpn = (identifiers.get("mpn") or "").strip() or None
        brand = (product.get("brand") or "").strip() or None

        categories = product.get("categories") or []
        category = categories[0].get("name") if categories else None

        for offer in product.get("offers") or []:
            url = (offer.get("productUrl") or offer.get("legacyProductUrl") or "").strip()
            if not name or not url:
                continue

            price, currency = _latest_price(offer)
            availability = (offer.get("availability") or "").strip().lower()

            offers.append(
                AffiliateOffer(
                    product_name=name,
                    affiliate_url=url,
                    store_name=(offer.get("programName") or path.stem).strip(),
                    ean=ean,
                    mpn=mpn,
                    brand=brand,
                    price=price,
                    currency=currency,
                    category=category,
                    in_stock=False if availability == "out of stock" else True if availability else None,
                    network="tradedoubler",
                    feed_id=str(offer.get("feedId") or "") or None,
                    source_file=path.name,
                )
            )

    return offers
