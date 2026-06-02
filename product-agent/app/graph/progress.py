"""Human-readable progress messages while the graph runs."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from app.graph.graph import get_graph
from app.graph.state import ProductState, initial_state


def _pending_message(node: str, update: dict[str, Any]) -> str | None:
    if node == "caminho_1_ollie" and not update.get("ollie_found"):
        return "A classificar tipo de produto..."
    if node == "classify_energy":
        if update.get("is_energy_product"):
            return "A pesquisar no EPREL..."
        return "A pesquisar no GFK..."
    if node == "caminho_2_eprel" and not update.get("eprel_found"):
        return "A gerar resposta com as fontes disponíveis..."
    if node == "caminho_3_gfk" and not update.get("gfk_found"):
        return "A pesquisar no Exa (produtos)..."
    if node == "caminho_4_exa_products" and not update.get("has_affiliates"):
        return "A pesquisar reviews no Exa..."
    if node == "caminho_5_exa_reviews":
        return "A gerar resposta final..."
    if node in {"caminho_1_ollie", "caminho_2_eprel", "caminho_3_gfk", "caminho_4_exa_products"}:
        return "A gerar resposta final..."
    return None


def messages_for_node(node: str, update: dict[str, Any]) -> list[str]:
    messages: list[str] = []

    if node == "caminho_1_ollie":
        if update.get("ollie_found"):
            messages.append("Encontrei informação no Ollie.")
        else:
            messages.append("Não encontrei no Ollie.")
    elif node == "classify_energy":
        if update.get("is_energy_product"):
            messages.append("Produto de eficiência energética — caminho EPREL.")
        else:
            messages.append("Produto geral — caminho GFK.")
    elif node == "caminho_2_eprel":
        if update.get("eprel_found"):
            messages.append("Encontrei dados no EPREL.")
        else:
            messages.append("Não encontrei no EPREL.")
    elif node == "caminho_3_gfk":
        if update.get("gfk_found"):
            messages.append("Encontrei dados no GFK.")
        else:
            messages.append("Não encontrei no GFK.")
    elif node == "caminho_4_exa_products":
        products = (update.get("exa_product_data") or {}).get("results") or []
        if products:
            messages.append(f"Encontrei {len(products)} resultado(s) no Exa.")
        else:
            messages.append("Não encontrei produtos no Exa.")
        if update.get("has_affiliates"):
            count = len(update.get("affiliate_links") or [])
            messages.append(f"Encontrei {count} link(s) de afiliados.")
        else:
            messages.append("Não encontrei links de afiliados.")
    elif node == "caminho_5_exa_reviews":
        count = len(update.get("reviews") or [])
        if count:
            messages.append(f"Encontrei {count} review(s) no Exa.")
        else:
            messages.append("Não encontrei reviews no Exa.")
    elif node == "respond":
        messages.append("Resposta gerada.")

    pending = _pending_message(node, update)
    if pending:
        messages.append(pending)

    return messages


async def astream_graph_progress(
    query: str,
    intent: str = "product_info",
    *,
    prefix: str | None = None,
) -> AsyncIterator[tuple[str, Any]]:
    """Yield ``(\"log\", message)`` events and a final ``(\"state\", ProductState)``."""
    graph = get_graph()
    label = f"{prefix}: " if prefix else ""
    yield ("log", f"{label}A pesquisar no Ollie...")

    final_state: ProductState | None = None

    async for mode, chunk in graph.astream(
        initial_state(query, intent),
        stream_mode=["updates", "values"],
    ):
        if mode == "updates":
            for node, update in chunk.items():
                for message in messages_for_node(node, update):
                    yield ("log", f"{label}{message}")
        elif mode == "values":
            final_state = chunk

    if final_state is None:
        final_state = await graph.ainvoke(initial_state(query, intent))

    yield ("state", final_state)


async def invoke_graph_with_logs(
    query: str,
    intent: str = "product_info",
) -> tuple[ProductState, list[str]]:
    logs: list[str] = []
    final_state: ProductState | None = None

    async for kind, payload in astream_graph_progress(query, intent):
        if kind == "log":
            logs.append(payload)
        elif kind == "state":
            final_state = payload

    assert final_state is not None
    return final_state, logs


def state_to_result(state: ProductState) -> dict[str, Any]:
    return {
        "final_response": state.get("final_response", ""),
        "source": state.get("source", "unknown"),
        "affiliate_links": state.get("affiliate_links", []),
        "reviews": state.get("reviews", []),
    }
