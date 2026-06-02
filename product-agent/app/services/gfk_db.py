"""Direct SQL Server access for GFK product data."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.config import Settings, get_settings
from app.logging_config import get_logger

logger = get_logger(__name__)

QUERIES_PATH = Path(__file__).parent / "gfk_queries.sql"

# Default search query — adjust columns/table when schema is known
DEFAULT_SEARCH_SQL = """
SELECT TOP (:limit)
    ProductName AS name,
    Brand AS brand,
    Model AS model,
    EAN AS ean,
    Category AS category,
    Specifications AS specifications
FROM Products
WHERE ProductName LIKE :pattern
   OR Brand LIKE :pattern
   OR Model LIKE :pattern
   OR EAN LIKE :pattern
ORDER BY ProductName
"""


@dataclass
class GfkSearchResult:
    found: bool
    products: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


class GfkDbClientProtocol(Protocol):
    async def search_product(self, query: str, limit: int = 5) -> GfkSearchResult: ...


def _load_search_sql() -> str:
    if QUERIES_PATH.exists():
        return QUERIES_PATH.read_text(encoding="utf-8")
    return DEFAULT_SEARCH_SQL


def _to_aioodbc_url(url: str) -> str:
    """Convert mssql+pyodbc URL to mssql+aioodbc for async SQLAlchemy."""
    if url.startswith("mssql+pyodbc://"):
        return url.replace("mssql+pyodbc://", "mssql+aioodbc://", 1)
    return url


class MockGfkDbClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def search_product(self, query: str, limit: int = 5) -> GfkSearchResult:
        if self.settings.mock_gfk_found:
            return GfkSearchResult(
                found=True,
                products=[
                    {
                        "name": f"Produto GFK mock: {query}",
                        "brand": "MockBrand",
                        "model": "MockModel",
                        "source": "gfk_mock",
                    }
                ],
            )
        return GfkSearchResult(found=False, products=[])


class GfkDbClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._engine: AsyncEngine | None = None
        self._search_sql = _load_search_sql()

    def _get_engine(self) -> AsyncEngine:
        if self._engine is None:
            url = self.settings.gfk_connection_url
            if not url:
                raise ValueError("GFK database URL is not configured")
            self._engine = create_async_engine(
                _to_aioodbc_url(url),
                pool_pre_ping=True,
            )
        return self._engine

    async def search_product(self, query: str, limit: int = 5) -> GfkSearchResult:
        pattern = f"%{query}%"
        try:
            engine = self._get_engine()
            async with engine.connect() as conn:
                result = await asyncio.wait_for(
                    conn.execute(
                        text(self._search_sql),
                        {"pattern": pattern, "limit": limit},
                    ),
                    timeout=self.settings.sql_timeout,
                )
                rows = [dict(row._mapping) for row in result.mappings()]
            found = len(rows) > 0
            return GfkSearchResult(found=found, products=rows)
        except Exception as exc:
            logger.error("gfk_db.error", error=str(exc), query=query)
            return GfkSearchResult(found=False, products=[], raw={"error": str(exc)})

    async def close(self) -> None:
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None


def get_gfk_db_client(settings: Settings | None = None) -> GfkDbClientProtocol:
    settings = settings or get_settings()
    if settings.gfk_connection_url:
        return GfkDbClient(settings)
    return MockGfkDbClient(settings)
