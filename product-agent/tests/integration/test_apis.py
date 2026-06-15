"""Integration tests — check that external APIs and services respond."""

from __future__ import annotations

import os

import httpx
import pytest
from langchain_core.messages import HumanMessage

from app.config import get_settings

EPREL_BASE_URL = "https://eprel.ec.europa.eu/api/products"


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _skip_if_missing(value: str, name: str) -> str:
    if not value:
        pytest.skip(f"{name} not configured in .env")
    return value


def _skip_if_placeholder(value: str, name: str) -> str:
    value = _skip_if_missing(value, name)
    if value.startswith("<"):
        pytest.skip(f"{name} is still a placeholder in .env")
    return value


@pytest.mark.asyncio
async def test_llm_responds():
    settings = get_settings()
    if settings.llm_provider == "azure":
        _skip_if_missing(settings.azure_openai_api_key, "AZURE_OPENAI_API_KEY")
    elif settings.llm_provider == "openai":
        _skip_if_missing(settings.openai_api_key, "OPENAI_API_KEY")
    else:
        _skip_if_missing(settings.anthropic_api_key, "ANTHROPIC_API_KEY")

    from app.services.llm import get_fast_llm

    llm = get_fast_llm()
    assert llm is not None

    response = await llm.ainvoke([HumanMessage(content="Responde apenas: sim")])
    text = str(response.content).strip().lower()
    assert text and ("sim" in text or "yes" in text)


@pytest.mark.asyncio
async def test_exa_search():
    _skip_if_missing(get_settings().exa_api_key, "EXA_API_KEY")

    from app.services.exa_client import ExaClient

    client = ExaClient()
    try:
        results = await client.search_products("Dyson aspirador")
    finally:
        await client.close()

    assert len(results) > 0
    assert results[0].url.startswith("http")


@pytest.mark.asyncio
async def test_eprel_public_api():
    api_key = _skip_if_missing(_env("EPREL_API_KEY") or _env("VECTORSTORE_API_KEY"), "EPREL_API_KEY")
    base_url = (_env("EPREL_BASE_URL") or EPREL_BASE_URL).rstrip("/")

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{base_url}/refrigeratingappliances2019",
            headers={"x-api-key": api_key, "Accept": "application/json"},
            params={"size": 1},
        )

    assert response.status_code == 200
    assert (response.json().get("hits") or [])


@pytest.mark.asyncio
async def test_ollie_search():
    _skip_if_missing(_env("OLLIE_BASE_URL") or _env("OLLIE_API_URL"), "OLLIE_BASE_URL")
    _skip_if_placeholder(_env("OLLIE_API_KEY"), "OLLIE_API_KEY")

    from app.services.ollie_client import OllieClient

    client = OllieClient()
    try:
        result = await client.search("quero um Dyson aspirador")
    finally:
        await client.close()

    assert result.found is True, result.data.get("error") or result.answer[:200]


@pytest.mark.asyncio
async def test_gfk_database():
    settings = get_settings()
    if settings.mock_gfk_found:
        pytest.skip("MOCK_GFK_FOUND=true")
    if not settings.gfk_connection_url:
        pytest.skip("GFK_DB_URL not configured")
    if "user:pass@host" in settings.gfk_connection_url:
        pytest.skip("GFK_DB_URL still has placeholder values")

    try:
        import pyodbc  # noqa: F401
    except ImportError:
        pytest.skip("pyodbc/ODBC driver not installed")

    from app.services.gfk_db import get_gfk_db_client

    result = await get_gfk_db_client().search_product("Samsung", limit=1)
    assert result.found is True


@pytest.mark.asyncio
async def test_affiliates_database():
    settings = get_settings()
    if not settings.affiliates_db_url:
        pytest.skip("AFFILIATES_DB_URL not configured")

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    db_url = settings.affiliates_db_url
    if db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)

    engine = create_async_engine(db_url, pool_pre_ping=True)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:
        pytest.fail(f"Cannot connect to affiliates DB: {exc}")
    finally:
        await engine.dispose()
