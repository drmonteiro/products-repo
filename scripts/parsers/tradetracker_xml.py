"""Streaming parser for TradeTracker XML product feeds."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.parsers.models import AffiliateOffer
from scripts.parsers.utils import clean_ean, parse_price


def _property_map(product_elem: ET.Element) -> dict[str, str]:
    props: dict[str, str] = {}
    properties = product_elem.find("properties")
    if properties is None:
        return props
    for prop in properties.findall("property"):
        name = prop.get("name") or ""
        value_elem = prop.find("value")
        value = (value_elem.text or "").strip() if value_elem is not None else ""
        if name:
            props[name] = value
    return props


def _category_path(product_elem: ET.Element) -> str | None:
    categories = product_elem.find("categories")
    if categories is None:
        return None
    first = categories.find("category")
    if first is None:
        return None
    return (first.get("path") or first.text or "").strip() or None


def parse_tradetracker_xml(path: Path, store_name: str = "Servelec") -> list[AffiliateOffer]:
    offers: list[AffiliateOffer] = []

    for _event, elem in ET.iterparse(path, events=("end",)):
        if elem.tag != "product":
            continue

        name = (elem.findtext("name") or "").strip()
        url = (elem.findtext("URL") or "").strip()
        price_elem = elem.find("price")
        price_text = (price_elem.text or "").strip() if price_elem is not None else ""
        currency = price_elem.get("currency") if price_elem is not None else "EUR"

        props = _property_map(elem)
        brand = props.get("brand") or None
        ean = clean_ean(props.get("EAN") or props.get("ean"))
        category = props.get("categoryPath") or _category_path(elem)

        if not name or not url:
            elem.clear()
            continue

        stock_raw = props.get("stock")
        in_stock = None
        if stock_raw:
            try:
                in_stock = int(stock_raw) > 0
            except ValueError:
                in_stock = None

        offers.append(
            AffiliateOffer(
                product_name=name,
                affiliate_url=url,
                store_name=store_name,
                ean=ean,
                brand=brand,
                price=parse_price(price_text),
                currency=currency or "EUR",
                category=category,
                in_stock=in_stock,
                network="tradetracker",
                feed_id=elem.get("ID"),
                source_file=path.name,
            )
        )
        elem.clear()

    return offers
