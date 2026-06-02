"""Shared helpers for affiliate and review lookups."""

from __future__ import annotations

import asyncio
from typing import Any

from app.config import get_settings
from app.logging_config import get_logger
from app.services.affiliates_repository import AffiliatesRepository
from app.services.exa_client import ExaClient

logger = get_logger(__name__)


async def fetch_affiliates(
    query: str,
    *,
    name: str | None = None,
    ean: str | None = None,
    brand: str | None = None,
    repo: AffiliatesRepository | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    repo = repo or AffiliatesRepository()
    timeout = get_settings().affiliates_timeout
    try:
        links = await asyncio.wait_for(
            repo.search_as_dicts(query=query, name=name, ean=ean, brand=brand),
            timeout=timeout,
        )
        return links, len(links) > 0
    except asyncio.TimeoutError:
        logger.warning("affiliates.timeout", query=query)
        return [], False
    except Exception as exc:
        logger.error("affiliates.fetch_error", error=str(exc))
        return [], False


async def fetch_reviews(query: str, client: ExaClient | None = None) -> list[dict[str, Any]]:
    client = client or ExaClient()
    try:
        results = await client.search_reviews(query)
        return ExaClient.to_dict_list(results)
    except Exception as exc:
        logger.error("reviews.fetch_error", error=str(exc))
        return []


async def fetch_affiliates_and_reviews(
    query: str,
    *,
    name: str | None = None,
    ean: str | None = None,
    brand: str | None = None,
    repo: AffiliatesRepository | None = None,
    exa_client: ExaClient | None = None,
) -> tuple[list[dict[str, Any]], bool, list[dict[str, Any]]]:
    affiliates_task = fetch_affiliates(query, name=name, ean=ean, brand=brand, repo=repo)
    reviews_task = fetch_reviews(query, exa_client)
    affiliates_result, reviews_result = await asyncio.gather(
        affiliates_task,
        reviews_task,
        return_exceptions=True,
    )

    if isinstance(affiliates_result, Exception):
        logger.error("affiliates.parallel_error", error=str(affiliates_result))
        affiliate_links, has_affiliates = [], False
    else:
        affiliate_links, has_affiliates = affiliates_result

    if isinstance(reviews_result, Exception):
        logger.error("reviews.parallel_error", error=str(reviews_result))
        reviews: list[dict[str, Any]] = []
    else:
        reviews = reviews_result

    return affiliate_links, has_affiliates, reviews
