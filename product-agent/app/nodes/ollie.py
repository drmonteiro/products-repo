"""Path 1 — Ollie Expert Agents API (product-advisor-agent)."""

from __future__ import annotations

import time
from typing import Any

from app.graph.state import ProductState
from app.logging_config import get_logger
from app.nodes.affiliates import fetch_affiliates_and_reviews
from app.services.ollie_client import OllieClient

logger = get_logger(__name__)


async def caminho_1_ollie(state: ProductState) -> dict[str, Any]:
    start = time.perf_counter()
    query = state["query"]
    client = OllieClient()

    try:
        result = await client.search(query)
        update: dict[str, Any] = {
            "ollie_found": result.found,
            "ollie_data": result.data if result.found else None,
        }

        if result.found:
            affiliate_links, has_affiliates, reviews = await fetch_affiliates_and_reviews(query)
            update.update(
                {
                    "affiliate_links": affiliate_links,
                    "has_affiliates": has_affiliates,
                    "reviews": reviews,
                    "exa_reviews_data": reviews,
                    "source": "ollie",
                }
            )

        logger.info(
            "node.caminho_1_ollie",
            found=result.found,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            query=query,
        )
        return update
    except Exception as exc:
        logger.error("node.caminho_1_ollie.error", error=str(exc))
        return {"ollie_found": False, "ollie_data": None}
