"""Layer 1 tools — invoke Layer 2 graph and external services."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool

from app.graph.progress import invoke_graph_with_logs, state_to_result
from app.services.exa_client import ExaClient


def _product_data_from_state(state: dict[str, Any]) -> Any:
    return (
        state.get("ollie_data")
        or state.get("eprel_data")
        or state.get("gfk_data")
        or state.get("exa_product_data")
    )


@tool
async def pesquisar_produto(query: str) -> dict:
    """Pesquisa informação completa sobre um produto específico.
    Usa quando o utilizador quer saber detalhes, preço, onde comprar,
    ou qualquer informação sobre um produto concreto.
    Exemplos: "quero comprar um Dyson V15", "qual a garantia do Samsung S24?",
    "quanto custa o iPhone 16?", "especificações do LG OLED55C3"
    """
    state, logs = await invoke_graph_with_logs(query, intent="product_info")
    result = state_to_result(state)
    return {
        "product_data": _product_data_from_state(state),
        "affiliate_links": result["affiliate_links"],
        "reviews": result["reviews"],
        "source": result["source"],
        "final_response": result["final_response"],
        "progress_logs": logs,
    }


@tool
async def comparar_produtos(produto_1: str, produto_2: str) -> dict:
    """Compara dois produtos lado a lado.
    Usa quando o utilizador quer uma comparação directa entre produtos.
    Exemplos: "compara o Dyson V15 com o Xiaomi G11",
    "qual é melhor, Samsung S24 ou iPhone 16?"
    """
    state_1, logs_1 = await invoke_graph_with_logs(produto_1, intent="comparison")
    state_2, logs_2 = await invoke_graph_with_logs(produto_2, intent="comparison")
    result_1 = state_to_result(state_1)
    result_2 = state_to_result(state_2)
    return {
        "produto_1": {
            "query": produto_1,
            "product_data": _product_data_from_state(state_1),
            "affiliate_links": result_1["affiliate_links"],
            "reviews": result_1["reviews"],
            "source": result_1["source"],
            "final_response": result_1["final_response"],
            "progress_logs": logs_1,
        },
        "produto_2": {
            "query": produto_2,
            "product_data": _product_data_from_state(state_2),
            "affiliate_links": result_2["affiliate_links"],
            "reviews": result_2["reviews"],
            "source": result_2["source"],
            "final_response": result_2["final_response"],
            "progress_logs": logs_2,
        },
    }


@tool
async def pesquisar_reviews(query: str) -> dict:
    """Pesquisa reviews e opiniões sobre um produto.
    Usa quando o utilizador só quer saber opiniões, sem ficha técnica.
    Exemplos: "o que dizem sobre o Roomba i7?",
    "reviews do MacBook Air M3", "vale a pena o aspirador Bosch?"
    """
    exa = ExaClient()
    reviews = await exa.search_reviews(query)
    return {"reviews": ExaClient.to_dict_list(reviews), "query": query}


ALL_TOOLS = [pesquisar_produto, comparar_produtos, pesquisar_reviews]
