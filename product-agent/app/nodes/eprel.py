"""Path 2 — EPREL vector store search."""

from __future__ import annotations

import time
from typing import Any

from app.graph.state import ProductState
from app.logging_config import get_logger
from app.nodes.affiliates import fetch_affiliates_and_reviews
from app.services.vectorstore import get_eprel_vectorstore

logger = get_logger(__name__)


async def caminho_2_eprel(state: ProductState) -> dict[str, Any]:
    start = time.perf_counter()
    query = state["query"]

    try:
        client = get_eprel_vectorstore()
        result = await client.search(query)

        update: dict[str, Any] = {
            "eprel_found": result.found,
            "eprel_data": {"products": result.products, "raw": result.raw} if result.found else None,
            "source": "eprel",
        }

        product = result.products[0] if result.found and result.products else None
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
            }
        )

        logger.info(
            "node.caminho_2_eprel",
            found=result.found,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            query=query,
        )
        return update
    except Exception as exc:
        logger.error("node.caminho_2_eprel.error", error=str(exc))
        return {"eprel_found": False, "eprel_data": None, "source": "eprel"}
