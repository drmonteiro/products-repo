"""Path 3 — GFK SQL Server search."""

from __future__ import annotations

import time
from typing import Any

from app.graph.state import ProductState
from app.logging_config import get_logger
from app.nodes.affiliates import fetch_affiliates_and_reviews
from app.services.gfk_db import get_gfk_db_client

logger = get_logger(__name__)


async def caminho_3_gfk(state: ProductState) -> dict[str, Any]:
    start = time.perf_counter()
    query = state["query"]

    try:
        client = get_gfk_db_client()
        result = await client.search_product(query)

        update: dict[str, Any] = {
            "gfk_found": result.found,
            "gfk_data": {"products": result.products, "raw": result.raw} if result.found else None,
        }

        if result.found:
            product = result.products[0] if result.products else None
            affiliate_links, has_affiliates, reviews = await fetch_affiliates_and_reviews(
                query,
                name=product.get("name") if product else None,
                ean=product.get("ean") if product else None,
                brand=product.get("brand") if product else None,
            )
            update.update(
                {
                    "affiliate_links": affiliate_links,
                    "has_affiliates": has_affiliates,
                    "reviews": reviews,
                    "exa_reviews_data": reviews,
                    "source": "gfk",
                }
            )

        logger.info(
            "node.caminho_3_gfk",
            found=result.found,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            query=query,
        )
        return update
    except Exception as exc:
        logger.error("node.caminho_3_gfk.error", error=str(exc))
        return {"gfk_found": False, "gfk_data": None}
