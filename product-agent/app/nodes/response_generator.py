"""Final response generation node."""

from __future__ import annotations

import json
import time
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.graph.state import ProductState
from app.logging_config import get_logger
from app.prompts.response_generator import RESPONSE_GENERATOR_PROMPT
from app.services.llm import get_quality_llm

logger = get_logger(__name__)


def _select_product_data(state: ProductState) -> dict[str, Any] | None:
    for key in ("ollie_data", "eprel_data", "gfk_data", "exa_product_data"):
        data = state.get(key)
        if data:
            return data
    return None


def _format_reviews_for_fallback(reviews: list[dict[str, Any]], limit: int = 5) -> list[str]:
    lines = [f"Reviews na web ({len(reviews)} encontradas):"]
    for review in reviews[:limit]:
        title = review.get("title") or "Review"
        url = review.get("url") or ""
        snippet = (review.get("snippet") or review.get("text") or "").strip()
        if len(snippet) > 280:
            snippet = snippet[:277].rstrip() + "..."
        entry = f"- {title}"
        if url:
            entry += f"\n  {url}"
        if snippet:
            entry += f"\n  {snippet}"
        lines.append(entry)
    if len(reviews) > limit:
        lines.append(f"- ... e mais {len(reviews) - limit} review(s)")
    return lines


def _fallback_response(state: ProductState) -> str:
    product_data = _select_product_data(state)
    parts = [f"Resposta sobre: {state['query']}"]

    if product_data:
        parts.append(
            f"Dados ({state.get('source', 'desconhecida')}): "
            f"{json.dumps(product_data, ensure_ascii=False)[:800]}"
        )
    else:
        parts.append("Não foram encontrados dados detalhados sobre este produto.")

    if state.get("affiliate_links"):
        parts.append("Links de compra disponíveis:")
        for link in state["affiliate_links"][:5]:
            parts.append(
                f"- {link.get('store_name', 'Loja')}: {link.get('url', '')} ({link.get('price', '')})"
            )

    reviews = state.get("reviews") or []
    if reviews:
        parts.extend(_format_reviews_for_fallback(reviews))

    return "\n".join(parts)


async def generate_response(state: ProductState) -> dict[str, Any]:
    start = time.perf_counter()
    product_data = _select_product_data(state)
    source = state.get("source") or "unknown"

    prompt = RESPONSE_GENERATOR_PROMPT.format(
        query=state["query"],
        product_data=json.dumps(product_data, ensure_ascii=False) if product_data else "Nenhum",
        source=source,
        affiliate_links=json.dumps(state.get("affiliate_links") or [], ensure_ascii=False),
        reviews=json.dumps(state.get("reviews") or [], ensure_ascii=False),
    )

    try:
        llm = get_quality_llm()
        if llm is None:
            final_response = _fallback_response(state)
        else:
            messages = [
                SystemMessage(content="És um assistente de produtos DECO Proteste."),
                HumanMessage(content=prompt),
            ]
            response = await llm.ainvoke(messages)
            final_response = str(response.content).strip() or _fallback_response(state)

        logger.info(
            "node.generate_response",
            source=source,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
        )
        return {"final_response": final_response, "source": source}
    except Exception as exc:
        logger.error("node.generate_response.error", error=str(exc))
        return {"final_response": _fallback_response(state), "source": source}
