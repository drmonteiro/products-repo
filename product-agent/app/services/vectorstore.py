"""EPREL vector store client (API-based)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.services.cache import vectorstore_cache

logger = get_logger(__name__)


@dataclass
class VectorSearchResult:
    found: bool
    products: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


class EprelVectorStoreClient(Protocol):
    async def search(self, query: str, limit: int = 5) -> VectorSearchResult: ...


class MockEprelVectorStoreClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def search(self, query: str, limit: int = 5) -> VectorSearchResult:
        if self.settings.mock_eprel_found:
            return VectorSearchResult(
                found=True,
                products=[
                    {
                        "name": f"Produto EPREL mock para: {query}",
                        "energy_class": "A",
                        "source": "eprel_mock",
                    }
                ],
            )
        return VectorSearchResult(found=False, products=[])


class HttpEprelVectorStoreClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.timeout = self.settings.vectorstore_timeout
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def search(self, query: str, limit: int = 5) -> VectorSearchResult:
        if not self.settings.eprel_api_url:
            logger.warning("eprel_vectorstore.no_url")
            return VectorSearchResult(found=False, products=[])

        cached = vectorstore_cache.get("eprel", f"{query}:{limit}")
        if cached is not None:
            logger.info("eprel_vectorstore.cache_hit", query=query)
            return cached

        headers = {"Content-Type": "application/json"}
        if self.settings.vectorstore_api_key:
            headers["Authorization"] = f"Bearer {self.settings.vectorstore_api_key}"

        try:
            client = await self._get_client()
            response = await client.post(
                self.settings.eprel_api_url,
                headers=headers,
                json={"query": query, "limit": limit},
            )
            response.raise_for_status()
            data = response.json()
        except httpx.TimeoutException as exc:
            logger.warning("eprel_vectorstore.timeout", error=str(exc))
            return VectorSearchResult(found=False, products=[])
        except Exception as exc:
            logger.error("eprel_vectorstore.error", error=str(exc))
            return VectorSearchResult(found=False, products=[])

        products = data.get("products") or []
        result = VectorSearchResult(
            found=bool(data.get("found") or products),
            products=products,
            raw=data,
        )
        vectorstore_cache.set("eprel", f"{query}:{limit}", result)
        return result


def get_eprel_vectorstore(settings: Settings | None = None) -> EprelVectorStoreClient:
    settings = settings or get_settings()
    if settings.eprel_api_url:
        return HttpEprelVectorStoreClient(settings)
    return MockEprelVectorStoreClient(settings)
