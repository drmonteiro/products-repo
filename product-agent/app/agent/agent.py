"""Layer 1 agent — LLM with tools routing to Layer 2 graph."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.agent.tools import (
    ALL_TOOLS,
    _product_data_from_state,
    comparar_produtos,
    pesquisar_produto,
    pesquisar_reviews,
)
from app.graph.progress import astream_graph_progress, invoke_graph_with_logs, state_to_result
from app.logging_config import get_logger
from app.prompts.agent_system import (
    AGENT_SYSTEM_PROMPT,
    COMPARISON_SYNTHESIS_PROMPT,
    REVIEWS_SYNTHESIS_PROMPT,
)
from app.services.exa_client import ExaClient
from app.services.llm import get_fast_llm, get_quality_llm

logger = get_logger(__name__)

_TOOL_MAP = {
    "pesquisar_produto": pesquisar_produto,
    "comparar_produtos": comparar_produtos,
    "pesquisar_reviews": pesquisar_reviews,
}


def _sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


async def _execute_tool(name: str, args: dict[str, Any]) -> Any:
    tool_fn = _TOOL_MAP.get(name)
    if tool_fn is None:
        raise ValueError(f"Unknown tool: {name}")
    return await tool_fn.ainvoke(args)


async def _synthesize_with_quality_llm(prompt: str) -> str:
    llm = get_quality_llm()
    if llm is None:
        return prompt
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return str(response.content).strip()


async def _synthesize_comparison(query: str, tool_result: dict[str, Any]) -> str:
    p1 = tool_result["produto_1"]
    p2 = tool_result["produto_2"]
    prompt = COMPARISON_SYNTHESIS_PROMPT.format(
        query=query,
        name_1=p1["query"],
        data_1=json.dumps(p1, ensure_ascii=False, default=str)[:3000],
        name_2=p2["query"],
        data_2=json.dumps(p2, ensure_ascii=False, default=str)[:3000],
    )
    return await _synthesize_with_quality_llm(prompt)


async def _synthesize_reviews(query: str, tool_result: dict[str, Any]) -> str:
    prompt = REVIEWS_SYNTHESIS_PROMPT.format(
        query=query,
        reviews=json.dumps(tool_result.get("reviews", []), ensure_ascii=False, default=str)[:4000],
    )
    return await _synthesize_with_quality_llm(prompt)


def _merge_tool_result(
    query: str,
    tool_name: str,
    tool_result: Any,
) -> dict[str, Any]:
    if tool_name == "pesquisar_produto":
        return {
            "final_response": tool_result.get("final_response") or "",
            "source": tool_result.get("source", "unknown"),
            "affiliate_links": tool_result.get("affiliate_links", []),
            "reviews": tool_result.get("reviews", []),
            "progress_logs": tool_result.get("progress_logs", []),
        }

    if tool_name == "comparar_produtos":
        return {
            "final_response": "",
            "source": "comparison",
            "affiliate_links": (
                tool_result["produto_1"].get("affiliate_links", [])
                + tool_result["produto_2"].get("affiliate_links", [])
            ),
            "reviews": (
                tool_result["produto_1"].get("reviews", [])
                + tool_result["produto_2"].get("reviews", [])
            ),
            "progress_logs": (
                tool_result["produto_1"].get("progress_logs", [])
                + tool_result["produto_2"].get("progress_logs", [])
            ),
            "_comparison_data": tool_result,
        }

    if tool_name == "pesquisar_reviews":
        return {
            "final_response": "",
            "source": "reviews",
            "affiliate_links": [],
            "reviews": tool_result.get("reviews", []),
            "progress_logs": tool_result.get("progress_logs", []),
            "_reviews_data": tool_result,
        }

    return {
        "final_response": str(tool_result),
        "source": "unknown",
        "affiliate_links": [],
        "reviews": [],
        "progress_logs": [],
    }


def _state_to_tool_result(state: dict[str, Any], *, query: str, logs: list[str]) -> dict[str, Any]:
    result = state_to_result(state)
    return {
        "query": query,
        "product_data": _product_data_from_state(state),
        "affiliate_links": result["affiliate_links"],
        "reviews": result["reviews"],
        "source": result["source"],
        "final_response": result["final_response"],
        "progress_logs": logs,
    }


async def _run_graph_logged(
    query: str,
    intent: str = "product_info",
    *,
    prefix: str | None = None,
    on_log: Any | None = None,
) -> dict[str, Any]:
    logs: list[str] = []
    final_state: dict[str, Any] | None = None

    async for kind, payload in astream_graph_progress(query, intent, prefix=prefix):
        if kind == "log":
            logs.append(payload)
            if on_log:
                on_log(payload)
        elif kind == "state":
            final_state = payload

    assert final_state is not None
    return _state_to_tool_result(final_state, query=query, logs=logs)


async def _fallback_graph(query: str) -> dict[str, Any]:
    """Direct graph invocation when no LLM available for Layer 1."""
    state, logs = await invoke_graph_with_logs(query, intent="product_info")
    result = state_to_result(state)
    result["progress_logs"] = logs
    return result


async def _resolve_agent_query(
    query: str,
    *,
    on_log: Any | None = None,
) -> dict[str, Any]:
    if on_log:
        on_log("A analisar a pergunta...")

    llm = get_fast_llm()
    if llm is None:
        logger.warning("agent.no_fast_llm_fallback_graph")
        if on_log:
            on_log("LLM indisponível — a usar grafo de pesquisa directamente.")
        return await _fallback_graph(query)

    agent = llm.bind_tools(ALL_TOOLS)
    messages = [
        SystemMessage(content=AGENT_SYSTEM_PROMPT),
        HumanMessage(content=query),
    ]

    response: AIMessage = await agent.ainvoke(messages)

    if not response.tool_calls:
        if on_log:
            on_log("Pergunta geral — resposta directa (sem pesquisa de produto).")
        return {
            "final_response": str(response.content).strip(),
            "source": "general",
            "affiliate_links": [],
            "reviews": [],
            "progress_logs": [],
        }

    tool_call = response.tool_calls[0]
    tool_name = tool_call["name"]
    tool_args = tool_call.get("args") or {}

    logger.info("agent.tool_call", tool=tool_name, args=tool_args)
    if on_log:
        on_log(f"Ferramenta seleccionada: {tool_name}.")

    try:
        if tool_name == "pesquisar_produto":
            product_query = tool_args.get("query", query)
            tool_result = await _run_graph_logged(
                product_query,
                intent="product_info",
                on_log=on_log,
            )
        elif tool_name == "comparar_produtos":
            p1 = tool_args.get("produto_1", "")
            p2 = tool_args.get("produto_2", "")
            result_1 = await _run_graph_logged(p1, intent="comparison", prefix="Produto 1", on_log=on_log)
            result_2 = await _run_graph_logged(p2, intent="comparison", prefix="Produto 2", on_log=on_log)
            tool_result = {"produto_1": result_1, "produto_2": result_2}
        elif tool_name == "pesquisar_reviews":
            if on_log:
                on_log("A pesquisar reviews no Exa...")
            reviews = await ExaClient().search_reviews(tool_args.get("query", query))
            tool_result = {
                "reviews": ExaClient.to_dict_list(reviews),
                "query": tool_args.get("query", query),
                "progress_logs": ["Reviews obtidas do Exa." if reviews else "Não encontrei reviews no Exa."],
            }
            if on_log:
                on_log(tool_result["progress_logs"][0])
        else:
            tool_result = await _execute_tool(tool_name, tool_args)
    except Exception as exc:
        logger.error("agent.tool_error", tool=tool_name, error=str(exc))
        if on_log:
            on_log(f"Erro na ferramenta {tool_name} — fallback para grafo.")
        return await _fallback_graph(query)

    merged = _merge_tool_result(query, tool_name, tool_result)

    if tool_name == "comparar_produtos":
        if on_log:
            on_log("A gerar comparação final...")
        merged["final_response"] = await _synthesize_comparison(
            query, merged.pop("_comparison_data")
        )
    elif tool_name == "pesquisar_reviews":
        if on_log:
            on_log("A gerar resumo de reviews...")
        merged["final_response"] = await _synthesize_reviews(
            query, merged.pop("_reviews_data")
        )
    elif not merged["final_response"]:
        if on_log:
            on_log("A gerar resposta final...")
        merged["final_response"] = await _synthesize_with_quality_llm(
            f"Resume estes dados sobre '{query}':\n{json.dumps(tool_result, ensure_ascii=False, default=str)}"
        )

    merged.pop("_comparison_data", None)
    merged.pop("_reviews_data", None)
    return merged


async def run_agent(query: str) -> dict[str, Any]:
    """Run Layer 1 agent; may invoke Layer 2 graph via tools."""
    return await _resolve_agent_query(query)


async def run_agent_stream(query: str) -> AsyncIterator[str]:
    """Stream progress logs and final response as Server-Sent Events."""
    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()

    def on_log(message: str) -> None:
        queue.put_nowait(("log", message))

    async def worker() -> None:
        try:
            result = await _resolve_agent_query(query, on_log=on_log)
            queue.put_nowait(("done", result))
        except Exception as exc:
            logger.error("agent.stream_error", error=str(exc))
            queue.put_nowait(("error", str(exc)))

    task = asyncio.create_task(worker())
    result: dict[str, Any] | None = None

    while result is None:
        kind, payload = await queue.get()
        if kind == "log":
            yield _sse({"log": payload})
        elif kind == "done":
            result = payload
        elif kind == "error":
            yield _sse({"log": f"Erro: {payload}"})
            yield "data: [DONE]\n\n"
            await task
            return

    await task

    text = result.get("final_response", "")

    llm = get_quality_llm()
    if llm is not None and result.get("source") in ("comparison", "reviews"):
        prompt = text if text else json.dumps(result, ensure_ascii=False)
        async for chunk in llm.astream([HumanMessage(content=prompt)]):
            if chunk.content:
                yield _sse({"text": str(chunk.content)})
    else:
        chunk_size = 40
        for i in range(0, len(text), chunk_size):
            yield _sse({"text": text[i : i + chunk_size]})

    yield _sse(
        {
            "source": result.get("source"),
            "affiliate_links": result.get("affiliate_links", []),
            "reviews": result.get("reviews", []),
            "has_reviews": len(result.get("reviews") or []) > 0,
            "steps": result.get("progress_logs", []),
        }
    )
    yield "data: [DONE]\n\n"
