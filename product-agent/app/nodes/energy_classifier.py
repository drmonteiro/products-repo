"""Energy product classification."""

from __future__ import annotations

import time
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.graph.state import ProductState
from app.logging_config import get_logger
from app.prompts.energy_classifier import ENERGY_CLASSIFIER_PROMPT
from app.services.llm import get_fast_llm

logger = get_logger(__name__)

ENERGY_KEYWORDS = (
    "frigorífico",
    "frigorifico",
    "congelador",
    "máquina de lavar",
    "maquina de lavar",
    "esquentador",
    "ar condicionado",
    "lâmpada",
    "lampada",
    "led",
    "eficiência energética",
    "eficiencia energetica",
    "classe energética",
    "classe energetica",
    "eprel",
    "forno",
    "secadora",
    "termoacumulador",
    "aquecedor",
    "micro-ondas",
    "microondas",
    "aspirador",
    "televisão",
    "televisao",
    "tv",
    "energia",
)


def _keyword_classify(query: str) -> bool | None:
    lower = query.lower()
    if any(keyword in lower for keyword in ENERGY_KEYWORDS):
        return True
    return None


async def _llm_classify(query: str) -> bool:
    llm = get_fast_llm()
    if llm is None:
        logger.warning("energy_classifier.no_llm_fallback_false")
        return False

    messages = [
        SystemMessage(content=ENERGY_CLASSIFIER_PROMPT),
        HumanMessage(content=f"Pergunta do utilizador: {query}"),
    ]
    response = await llm.ainvoke(messages)
    text = str(response.content).strip().lower()
    return text.startswith("sim") or text == "yes" or "sim" in text.split()[0:1]


async def classify_energy(state: ProductState) -> dict[str, Any]:
    start = time.perf_counter()
    query = state["query"]

    try:
        keyword_result = _keyword_classify(query)
        if keyword_result is not None:
            is_energy = keyword_result
        else:
            is_energy = await _llm_classify(query)

        logger.info(
            "node.classify_energy",
            is_energy_product=is_energy,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            query=query,
        )
        return {"is_energy_product": is_energy}
    except Exception as exc:
        logger.error("node.classify_energy.error", error=str(exc))
        return {"is_energy_product": False}
