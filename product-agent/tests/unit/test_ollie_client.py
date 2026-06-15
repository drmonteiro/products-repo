"""Tests for Ollie Expert Agents API client."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.config import Settings
from app.services.ollie_client import OllieClient, _detect_found, _parse_complete_payload


def _request_url(settings: Settings) -> str | None:
    return OllieClient(settings=settings)._request_url()


def test_request_url_from_base():
    settings = Settings(
        ollie_base_url="https://api.euroconsumers.org",
        ollie_agent="product-advisor-agent",
        ollie_chat_mode="complete",
    )
    assert _request_url(settings) == (
        "https://api.euroconsumers.org/api/euroconsumers/agents/product-advisor-agent/complete"
    )


def test_request_url_override():
    settings = Settings(
        ollie_api_url="https://custom.host/api/euroconsumers/agents/product-advisor-agent/complete",
    )
    assert _request_url(settings) == (
        "https://custom.host/api/euroconsumers/agents/product-advisor-agent/complete"
    )


def test_parse_complete_payload():
    answer, data = _parse_complete_payload(
        {
            "answer": "Top washing machines.",
            "structuredOutput": {
                "answer": "Top washing machines.",
                "products": ["35254_91352"],
                "sources": [{"url": "https://example.com", "name": "Guide"}],
            },
        }
    )
    assert answer == "Top washing machines."
    assert data["products"] == ["35254_91352"]
    assert len(data["sources"]) == 1


def test_detect_found_with_product_ids():
    assert _detect_found("não encontrei", products=["35254_91352"]) is True


@pytest.mark.asyncio
async def test_search_complete_success():
    settings = Settings(
        ollie_base_url="https://api.euroconsumers.org",
        ollie_api_key="test-key",
        ollie_tenant="decoproteste",
        ollie_timeout=5.0,
    )
    client = OllieClient(settings=settings)

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {
        "answer": "Samsung WW90T é uma boa opção.",
        "structuredOutput": {
            "answer": "Samsung WW90T é uma boa opção.",
            "products": ["123_456"],
            "sources": [],
        },
    }

    with patch.object(client, "_get_client", new_callable=AsyncMock) as mock_get:
        http = AsyncMock()
        http.post = AsyncMock(return_value=mock_response)
        mock_get.return_value = http

        result = await client.search("frigorífico Samsung")

    assert result.found is True
    assert "Samsung" in result.answer
    assert result.data["products"] == ["123_456"]
    http.post.assert_called_once()
    call_kwargs = http.post.call_args.kwargs
    assert call_kwargs["json"] == {"message": "frigorífico Samsung"}
    assert call_kwargs["headers"]["X-API-Key"] == "test-key"
    assert call_kwargs["headers"]["X-Tenant"] == "decoproteste"


@pytest.mark.asyncio
async def test_search_missing_api_key():
    settings = Settings(ollie_base_url="https://api.euroconsumers.org", ollie_api_key="")
    client = OllieClient(settings=settings)
    result = await client.search("test")
    assert result.found is False
    assert result.data.get("error") == "missing_api_key"
