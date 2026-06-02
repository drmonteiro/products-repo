"""Unit tests for individual nodes and services."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.config import Settings
from app.nodes.energy_classifier import _keyword_classify, classify_energy
from app.nodes.response_generator import (
    _fallback_response,
    _format_reviews_for_fallback,
    _select_product_data,
    generate_response,
)
from app.services.affiliate_utils import clean_ean
from app.services.ollie_client import _detect_found, simplify_product_query
from app.services.vectorstore import MockEprelVectorStoreClient


def test_detect_found_positive():
    assert _detect_found("Este frigorífico Samsung tem classe A.") is True


def test_detect_found_negative():
    assert _detect_found("Não encontrei informação sobre este produto.") is False


def test_simplify_product_query():
    assert "Portugal" not in simplify_product_query("melhor frigorífico em Portugal")


def test_keyword_classify_energy():
    assert _keyword_classify("frigorífico Samsung") is True


def test_keyword_classify_unknown():
    assert _keyword_classify("iPhone 15") is None


def test_select_product_data_priority():
    state = {
        "ollie_data": {"a": 1},
        "eprel_data": {"b": 2},
        "gfk_data": None,
        "exa_product_data": None,
    }
    assert _select_product_data(state) == {"a": 1}


@pytest.mark.asyncio
async def test_classify_energy_keyword():
    result = await classify_energy({"query": "máquina de lavar Bosch"})
    assert result["is_energy_product"] is True


@pytest.mark.asyncio
async def test_classify_energy_non_energy():
    with patch("app.nodes.energy_classifier._llm_classify", AsyncMock(return_value=False)):
        result = await classify_energy({"query": "capa iPhone"})
    assert result["is_energy_product"] is False


@pytest.mark.asyncio
async def test_mock_eprel_vectorstore():
    client = MockEprelVectorStoreClient()
    result = await client.search("frigorífico")
    assert result.found is False


def test_clean_ean_normalizes():
    assert clean_ean("07333394056142") == "7333394056142"


def test_affiliates_db_json_legacy(tmp_path):
    from app.services.affiliates_db import AffiliatesDb

    data = [
        {
            "product_name": "Samsung TV 55",
            "price": "499",
            "url": "https://shop.example/tv",
            "store_name": "Worten",
        }
    ]
    (tmp_path / "offers.json").write_text(json.dumps(data), encoding="utf-8")

    settings = Settings(_env_file=None, affiliates_data_dir=tmp_path)
    db = AffiliatesDb(settings=settings)
    links = db.search("Samsung TV")
    assert len(links) == 1
    assert links[0].store_name == "Worten"


@pytest.mark.asyncio
async def test_generate_response_fallback():
    state = {
        "query": "test product",
        "source": "exa",
        "ollie_data": None,
        "eprel_data": None,
        "gfk_data": None,
        "exa_product_data": {"results": [{"title": "Produto"}]},
        "affiliate_links": [],
        "reviews": [],
    }
    with patch("app.nodes.response_generator.get_quality_llm", return_value=None):
        result = await generate_response(state)
    assert "test product" in result["final_response"]


def test_fallback_response_with_affiliates():
    state = {
        "query": "TV",
        "source": "gfk",
        "ollie_data": None,
        "eprel_data": None,
        "gfk_data": {"products": [{"name": "TV"}]},
        "exa_product_data": None,
        "affiliate_links": [{"store_name": "Fnac", "url": "http://fnac", "price": "300"}],
        "reviews": [{"title": "Review da TV", "url": "http://review", "snippet": "Excelente imagem."}],
    }
    text = _fallback_response(state)
    assert "Fnac" in text
    assert "Review da TV" in text
    assert "Excelente imagem" in text


def test_format_reviews_for_fallback_limits_entries():
    reviews = [{"title": f"R{i}", "url": f"http://r{i}", "snippet": "x"} for i in range(8)]
    lines = _format_reviews_for_fallback(reviews, limit=3)
    assert any("R0" in line for line in lines)
    assert any("mais 5 review" in line for line in lines)
