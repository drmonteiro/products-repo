"""Parser for Awin product feeds (CSV, pipe or comma separated)."""

from __future__ import annotations

import csv
from pathlib import Path

from scripts.parsers.models import AffiliateOffer
from scripts.parsers.utils import clean_ean, parse_in_stock, parse_price


def _detect_delimiter(path: Path) -> str:
    first_line = path.read_text(encoding="utf-8", errors="replace").splitlines()[0]
    if first_line.count("|") > first_line.count(","):
        return "|"
    return ","


def parse_awin_csv(path: Path) -> list[AffiliateOffer]:
    delimiter = _detect_delimiter(path)
    offers: list[AffiliateOffer] = []

    with path.open(encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        for row in reader:
            name = (row.get("product_name") or "").strip().strip('"')
            url = (row.get("aw_deep_link") or row.get("merchant_deep_link") or "").strip()
            store = (row.get("merchant_name") or "Loja").strip().strip('"')
            if not name or not url:
                continue

            offers.append(
                AffiliateOffer(
                    product_name=name,
                    affiliate_url=url,
                    store_name=store,
                    ean=clean_ean(row.get("ean") or row.get("product_GTIN")),
                    mpn=(row.get("mpn") or row.get("merchant_product_id") or "").strip() or None,
                    brand=(row.get("brand_name") or "").strip() or None,
                    price=parse_price(row.get("search_price") or row.get("display_price")),
                    currency=(row.get("currency") or "EUR").strip() or "EUR",
                    category=(row.get("merchant_category") or row.get("category_name") or "").strip() or None,
                    in_stock=parse_in_stock(row.get("in_stock") or row.get("stock_status")),
                    network="awin",
                    feed_id=(row.get("data_feed_id") or "").strip() or None,
                    source_file=path.name,
                )
            )

    return offers
