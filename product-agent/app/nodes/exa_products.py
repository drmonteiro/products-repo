"""Path 4 — Exa web product search."""

from __future__ import annotations

import time
from typing import Any

from app.graph.state import ProductState
from app.logging_config import get_logger
from app.nodes.affiliates import fetch_affiliates
from app.services.exa_client import ExaClient

logger = get_logger(__name__)


async def caminho_4_exa_products(state: ProductState) -> dict[str, Any]:
    start = time.perf_counter()
    query = state["query"]
    client = ExaClient()

    try:
        results = await client.search_products(query)
        product_dicts = ExaClient.to_dict_list(results)

        affiliate_links, has_affiliates = await fetch_affiliates(query)

        update: dict[str, Any] = {
            "exa_product_data": {"results": product_dicts} if product_dicts else None,
            "affiliate_links": affiliate_links,
            "has_affiliates": has_affiliates,
            "source": "exa",
        }

        logger.info(
            "node.caminho_4_exa_products",
            products=len(product_dicts),
            has_affiliates=has_affiliates,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            query=query,
        )
        return update
    except Exception as exc:
        logger.error("node.caminho_4_exa_products.error", error=str(exc))
        return {
            "exa_product_data": None,
            "affiliate_links": [],
            "has_affiliates": False,
            "source": "exa",
        }
