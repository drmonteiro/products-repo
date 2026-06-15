"""Integration tests for full graph paths."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.graph.graph import build_graph
from app.graph.state import initial_state


@pytest.fixture
def graph():
    return build_graph()


@pytest.mark.asyncio
async def test_path_1_ollie_found(graph):
    state = initial_state("Samsung frigorífico")

    with patch("app.nodes.ollie.OllieClient") as mock_cls:
        mock_cls.return_value.search = AsyncMock(
            return_value=type("R", (), {"found": True, "data": {"answer": "Produto encontrado"}})()
        )
        with patch(
            "app.nodes.affiliates.fetch_affiliates_and_reviews",
            AsyncMock(return_value=([], False, [])),
        ):
            result = await graph.ainvoke(state)

    assert result["source"] == "ollie"
    assert result["ollie_found"] is True
    assert result["final_response"]


@pytest.mark.asyncio
async def test_path_2_eprel(graph):
    state = initial_state("frigorífico classe A")

    with patch("app.nodes.ollie.OllieClient") as mock_ollie:
        mock_ollie.return_value.search = AsyncMock(
            return_value=type("R", (), {"found": False, "data": {}})()
        )
        with patch("app.nodes.eprel.get_eprel_vectorstore") as mock_eprel:
            mock_eprel.return_value.search = AsyncMock(
                return_value=type(
                    "R",
                    (),
                    {"found": True, "products": [{"name": "EPREL"}], "raw": {}},
                )()
            )
            with patch(
                "app.nodes.affiliates.fetch_affiliates_and_reviews",
                AsyncMock(return_value=([], False, [])),
            ):
                result = await graph.ainvoke(state)

    assert result["source"] == "eprel"
    assert result["is_energy_product"] is True
    assert result["final_response"]


@pytest.mark.asyncio
async def test_path_3_gfk(graph):
    state = initial_state("iPhone 15 Pro")

    with patch("app.nodes.ollie.OllieClient") as mock_ollie:
        mock_ollie.return_value.search = AsyncMock(
            return_value=type("R", (), {"found": False, "data": {}})()
        )
        with patch("app.nodes.gfk.get_gfk_db_client") as mock_gfk:
            mock_gfk.return_value.search_product = AsyncMock(
                return_value=type(
                    "R",
                    (),
                    {"found": True, "products": [{"name": "iPhone"}], "raw": {}},
                )()
            )
            with patch(
                "app.nodes.gfk.fetch_affiliates_and_reviews",
                AsyncMock(return_value=([{"url": "http://x"}], True, [])),
            ):
                result = await graph.ainvoke(state)

    assert result["source"] == "gfk"
    assert result["gfk_found"] is True
    assert result["has_affiliates"] is True


@pytest.mark.asyncio
async def test_path_4_exa_affiliates(graph):
    state = initial_state("auriculares bluetooth")

    with patch("app.nodes.ollie.OllieClient") as mock_ollie:
        mock_ollie.return_value.search = AsyncMock(
            return_value=type("R", (), {"found": False, "data": {}})()
        )
        with patch("app.nodes.gfk.get_gfk_db_client") as mock_gfk:
            mock_gfk.return_value.search_product = AsyncMock(
                return_value=type("R", (), {"found": False, "products": [], "raw": {}})()
            )
            with patch("app.nodes.exa_products.ExaClient") as mock_exa:
                mock_exa.return_value.search_products = AsyncMock(return_value=[])
                mock_exa.to_dict_list = MagicMock(return_value=[])
                with patch(
                    "app.nodes.exa_products.fetch_affiliates",
                    AsyncMock(return_value=([{"url": "http://shop"}], True)),
                ):
                    result = await graph.ainvoke(state)

    assert result["source"] == "exa"
    assert result["has_affiliates"] is True


@pytest.mark.asyncio
async def test_path_5_exa_reviews(graph):
    state = initial_state("cadeira gaming ergonomica")

    with patch("app.nodes.ollie.OllieClient") as mock_ollie:
        mock_ollie.return_value.search = AsyncMock(
            return_value=type("R", (), {"found": False, "data": {}})()
        )
        with patch("app.nodes.gfk.get_gfk_db_client") as mock_gfk:
            mock_gfk.return_value.search_product = AsyncMock(
                return_value=type("R", (), {"found": False, "products": [], "raw": {}})()
            )
            with patch("app.nodes.exa_products.ExaClient") as mock_exa:
                mock_exa.return_value.search_products = AsyncMock(return_value=[])
                mock_exa.to_dict_list = MagicMock(return_value=[])
                with patch(
                    "app.nodes.exa_products.fetch_affiliates",
                    AsyncMock(return_value=([], False)),
                ):
                    with patch(
                        "app.nodes.exa_reviews.fetch_reviews",
                        AsyncMock(return_value=[{"title": "Review", "url": "http://r", "snippet": "Bom"}]),
                    ):
                        result = await graph.ainvoke(state)

    assert result["source"] == "exa"
    assert result["has_affiliates"] is False
    assert len(result["reviews"]) == 1
    assert result["final_response"]
