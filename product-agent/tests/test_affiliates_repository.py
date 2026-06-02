"""Tests for PostgreSQL affiliate search."""

import pytest

from app.services.affiliates_repository import AffiliatesRepository


@pytest.mark.asyncio
async def test_search_by_product_name():
    repo = AffiliatesRepository()
    try:
        links = await repo.search(query="Brother ADS-4300N", limit=5)
    except ValueError:
        pytest.skip("AFFILIATES_DB_URL not configured")
    finally:
        await repo.close()

    if not links:
        pytest.skip("No affiliate data in database")

    assert any("Brother" in link.product_name for link in links)


@pytest.mark.asyncio
async def test_search_with_natural_language_query():
    repo = AffiliatesRepository()
    try:
        links = await repo.search(
            query="Quero comprar um scanner Brother ADS-4300N",
            limit=5,
        )
    except ValueError:
        pytest.skip("AFFILIATES_DB_URL not configured")
    finally:
        await repo.close()

    if not links:
        pytest.skip("No affiliate data in database")

    assert any("ADS-4300N" in link.product_name for link in links)
