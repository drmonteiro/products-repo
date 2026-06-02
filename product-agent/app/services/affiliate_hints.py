"""Extract product hints from graph state for affiliate search."""

from __future__ import annotations

from typing import Any


def _first_product(data: dict[str, Any] | None) -> dict[str, Any] | None:
    if not data:
        return None
    products = data.get("products")
    if isinstance(products, list) and products:
        first = products[0]
        return first if isinstance(first, dict) else None
    return data if isinstance(data, dict) else None


def extract_product_hints(state: dict[str, Any]) -> dict[str, str | None]:
    """Build search hints from GFK/EPREL/Ollie/Exa data already in state."""
    query = state.get("query") or ""

    for key in ("gfk_data", "eprel_data", "ollie_data", "exa_product_data"):
        data = state.get(key)
        if not data:
            continue

        if key == "exa_product_data":
            results = data.get("results") or []
            if results and isinstance(results[0], dict):
                title = results[0].get("title") or query
                return {"query": query, "name": title, "ean": None, "brand": None}
            continue

        if key == "ollie_data":
            products = data.get("products")
            if isinstance(products, list) and products:
                name = str(products[0])
            else:
                answer = data.get("answer") or data.get("raw")
                name = str(answer)[:200] if answer else query
            return {"query": query, "name": name, "ean": None, "brand": None}

        product = _first_product(data if isinstance(data, dict) else None)
        if product:
            return {
                "query": query,
                "name": (product.get("name") or product.get("product_name") or query).strip(),
                "ean": (product.get("ean") or product.get("EAN") or None),
                "brand": (product.get("brand") or product.get("Brand") or None),
            }

    return {"query": query, "name": query, "ean": None, "brand": None}
