"""Path 5 — Exa reviews fallback."""

from __future__ import annotations

import time
from typing import Any

from app.graph.state import ProductState
from app.logging_config import get_logger
from app.nodes.affiliates import fetch_reviews

logger = get_logger(__name__)


async def caminho_5_exa_reviews(state: ProductState) -> dict[str, Any]:
    start = time.perf_counter()
    query = state["query"]

    try:
        reviews = await fetch_reviews(query)

        update: dict[str, Any] = {
            "reviews": reviews,
            "exa_reviews_data": reviews,
            "source": state.get("source") or "exa",
        }

        logger.info(
            "node.caminho_5_exa_reviews",
            reviews=len(reviews),
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            query=query,
        )
        return update
    except Exception as exc:
        logger.error("node.caminho_5_exa_reviews.error", error=str(exc))
        return {"reviews": [], "exa_reviews_data": []}
