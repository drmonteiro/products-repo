"""Client for the Exa search API."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.services.ollie_client import simplify_product_query

logger = get_logger(__name__)


@dataclass
class ExaResult:
    title: str
    url: str
    snippet: str
    raw: dict[str, Any] = field(default_factory=dict)


class ExaClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.timeout = self.settings.exa_timeout
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-api-key": self.settings.exa_api_key,
        }

    async def _search(
        self,
        query: str,
        *,
        num_results: int = 20,
        include_domains: list[str] | None = None,
    ) -> list[ExaResult]:
        if not self.settings.exa_api_key:
            logger.warning("exa_client.no_api_key")
            return []

        body: dict[str, Any] = {
            "query": query,
            "useAutoprompt": True,
            "numResults": num_results,
            "contents": {"text": {"maxCharacters": 1500}},
        }
        if include_domains:
            body["includeDomains"] = include_domains

        try:
            client = await self._get_client()
            response = await client.post(
                self.settings.exa_search_url,
                headers=self._headers(),
                json=body,
            )
            response.raise_for_status()
            data = response.json()
        except httpx.TimeoutException as exc:
            logger.warning("exa_client.timeout", error=str(exc), query=query)
            return []
        except Exception as exc:
            logger.error("exa_client.error", error=str(exc), query=query)
            return []

        mapped: list[ExaResult] = []
        for row in data.get("results") or []:
            url = (row.get("url") or "").strip().replace("\n", "").replace("\r", "")
            mapped.append(
                ExaResult(
                    title=row.get("title") or "Produto",
                    url=url,
                    snippet=row.get("text") or "",
                    raw=row,
                )
            )

        unique: dict[str, ExaResult] = {}
        for item in mapped:
            if item.url:
                unique[item.url] = item
        return list(unique.values())[:10]

    async def search_products(self, query: str) -> list[ExaResult]:
        simplified = simplify_product_query(query)
        return await self._search(
            simplified,
            include_domains=self.settings.exa_domains_list,
        )

    async def search_reviews(self, query: str) -> list[ExaResult]:
        review_query = f"{query} review opinião avaliação"
        return await self._search(review_query, num_results=15)

    @staticmethod
    def to_dict_list(results: list[ExaResult]) -> list[dict[str, Any]]:
        return [
            {"title": r.title, "url": r.url, "snippet": r.snippet, "raw": r.raw}
            for r in results
        ]
