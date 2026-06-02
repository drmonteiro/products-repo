"""PostgreSQL-backed affiliate offers search."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.services.affiliate_utils import clean_ean
from app.services.affiliates_db import AffiliatesDb  # legacy file loader fallback

logger = get_logger(__name__)

SEARCH_BY_EAN_SQL = text("""
    SELECT product_name, ean, price, currency, affiliate_url, store_name, brand, network
    FROM affiliate_offers
    WHERE ean = :ean
    ORDER BY price NULLS LAST
    LIMIT :limit
""")

SEARCH_BY_NAME_SQL = text("""
    SELECT product_name, ean, price, currency, affiliate_url, store_name, brand, network
    FROM affiliate_offers
    WHERE product_name ILIKE :pattern
       OR similarity(product_name, :name) > :min_similarity
    ORDER BY similarity(product_name, :name) DESC, price NULLS LAST
    LIMIT :limit
""")

SEARCH_BY_NAME_WITH_BRAND_SQL = text("""
    SELECT product_name, ean, price, currency, affiliate_url, store_name, brand, network
    FROM affiliate_offers
    WHERE product_name ILIKE :pattern
       OR brand ILIKE :brand
       OR similarity(product_name, :name) > :min_similarity
    ORDER BY similarity(product_name, :name) DESC, price NULLS LAST
    LIMIT :limit
""")

MIN_NAME_SIMILARITY = 0.12


@dataclass
class AffiliateLink:
    product_name: str
    product_ean: str | None
    price: str
    url: str
    store_name: str
    brand: str | None = None
    network: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AffiliatesRepository:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._engine: AsyncEngine | None = None
        self._legacy = AffiliatesDb(settings)

    def _db_url(self) -> str | None:
        url = self.settings.affiliates_db_url
        if not url:
            return None
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        return url

    def _get_engine(self) -> AsyncEngine:
        if self._engine is None:
            db_url = self._db_url()
            if not db_url:
                raise ValueError("AFFILIATES_DB_URL is not configured")
            self._engine = create_async_engine(db_url, pool_pre_ping=True)
        return self._engine

    @staticmethod
    def _row_to_link(row: Any) -> AffiliateLink:
        mapping = dict(row._mapping)
        price = mapping.get("price")
        currency = mapping.get("currency") or "EUR"
        price_str = f"{price} {currency}" if price is not None else ""
        return AffiliateLink(
            product_name=mapping["product_name"],
            product_ean=mapping.get("ean"),
            price=price_str.strip(),
            url=mapping["affiliate_url"],
            store_name=mapping["store_name"],
            brand=mapping.get("brand"),
            network=mapping.get("network"),
        )

    async def search(
        self,
        *,
        query: str,
        name: str | None = None,
        ean: str | None = None,
        brand: str | None = None,
        limit: int = 10,
    ) -> list[AffiliateLink]:
        if not self._db_url():
            logger.warning("affiliates_repository.fallback_files")
            return [
                AffiliateLink(
                    product_name=r["product_name"],
                    product_ean=r.get("product_ean"),
                    price=r.get("price", ""),
                    url=r["url"],
                    store_name=r["store_name"],
                )
                for r in self._legacy.search_as_dicts(name or query, limit=limit)
            ]

        search_name = (name or query).strip()
        normalized_ean = clean_ean(ean)
        brand_pattern = f"%{brand}%" if brand else None

        try:
            engine = self._get_engine()
            async with engine.connect() as conn:
                if normalized_ean:
                    result = await conn.execute(
                        SEARCH_BY_EAN_SQL,
                        {"ean": normalized_ean, "limit": limit},
                    )
                    rows = result.fetchall()
                    if rows:
                        return [self._row_to_link(row) for row in rows]

                pattern = f"%{search_name}%"
                sql = SEARCH_BY_NAME_WITH_BRAND_SQL if brand_pattern else SEARCH_BY_NAME_SQL
                params: dict[str, Any] = {
                    "pattern": pattern,
                    "name": search_name,
                    "min_similarity": MIN_NAME_SIMILARITY,
                    "limit": limit,
                }
                if brand_pattern:
                    params["brand"] = brand_pattern
                result = await conn.execute(sql, params)
                rows = result.fetchall()
                return [self._row_to_link(row) for row in rows]
        except Exception as exc:
            logger.error("affiliates_repository.search_error", error=str(exc))
            return []

    async def search_as_dicts(self, **kwargs: Any) -> list[dict[str, Any]]:
        return [link.to_dict() for link in await self.search(**kwargs)]

    async def close(self) -> None:
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
