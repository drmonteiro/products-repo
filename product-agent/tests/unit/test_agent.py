"""Tests for Layer 1 agent (tools + routing)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.agent.agent import run_agent
from app.services.cache import TTLCache


@pytest.mark.asyncio
async def test_run_agent_direct_response_no_tools():
    mock_response = MagicMock()
    mock_response.tool_calls = []
    mock_response.content = "A classe energética A+++ indica máxima eficiência."

    mock_llm = MagicMock()
    mock_llm.bind_tools.return_value.ainvoke = AsyncMock(return_value=mock_response)

    with patch("app.agent.agent.get_fast_llm", return_value=mock_llm):
        result = await run_agent("o que é classe energética A+++?")

    assert result["source"] == "general"
    assert "eficiência" in result["final_response"].lower() or "classe" in result["final_response"].lower()


@pytest.mark.asyncio
async def test_run_agent_pesquisar_produto_tool():
    mock_response = MagicMock()
    mock_response.tool_calls = [
        {"name": "pesquisar_produto", "args": {"query": "Dyson V15"}, "id": "1"}
    ]
    mock_response.content = ""

    mock_llm = MagicMock()
    mock_llm.bind_tools.return_value.ainvoke = AsyncMock(return_value=mock_response)

    tool_result = {
        "product_data": {"name": "Dyson V15"},
        "affiliate_links": [{"url": "http://shop"}],
        "reviews": [],
        "source": "ollie",
        "final_response": "O Dyson V15 é um aspirador premium.",
    }

    with patch("app.agent.agent.get_fast_llm", return_value=mock_llm):
        with patch("app.agent.agent._run_graph_logged", AsyncMock(return_value=tool_result)):
            result = await run_agent("quero comprar um Dyson V15")

    assert result["source"] == "ollie"
    assert "Dyson" in result["final_response"]


@pytest.mark.asyncio
async def test_run_agent_fallback_graph_without_llm():
    with patch("app.agent.agent.get_fast_llm", return_value=None):
        with patch(
            "app.agent.agent._fallback_graph",
            AsyncMock(
                return_value={
                    "final_response": "Resposta fallback",
                    "source": "exa",
                    "affiliate_links": [],
                    "reviews": [],
                }
            ),
        ):
            result = await run_agent("iPhone 16")

    assert result["final_response"] == "Resposta fallback"
    assert result["source"] == "exa"


def test_ttl_cache_expires():
    cache = TTLCache[str](ttl_seconds=0)
    cache.set("ns", "query", "value")
    assert cache.get("ns", "query") is None


def test_ttl_cache_hit():
    cache = TTLCache[str](ttl_seconds=3600)
    cache.set("ns", "query", "value")
    assert cache.get("ns", "query") == "value"
