"""HTTP client for the Ollie Expert Agents API (Euroconsumers product advisor)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import httpx

from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.services.cache import ollie_cache

logger = get_logger(__name__)

AGENTS_API_PREFIX = "/api/euroconsumers/agents"

NOT_FOUND_PHRASES = (
    "não encontrei",
    "nao encontrei",
    "sem resultados",
    "não disponível",
    "nao disponivel",
    "não tenho informação",
    "nao tenho informacao",
    "não foi possível encontrar",
    "nao foi possivel encontrar",
)


@dataclass
class OllieResult:
    found: bool
    answer: str
    data: dict[str, Any]


def _detect_found(answer: str, products: list[Any] | None = None) -> bool:
    if products:
        return True
    if not answer or not answer.strip():
        return False
    lower = answer.lower()
    return not any(phrase in lower for phrase in NOT_FOUND_PHRASES)


def _parse_complete_payload(payload: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    answer = payload.get("answer") or ""
    structured = payload.get("structuredOutput")
    if not isinstance(structured, dict):
        structured = {}

    if not answer and isinstance(structured.get("answer"), str):
        answer = structured["answer"]

    data: dict[str, Any] = {
        "answer": answer,
        "products": structured.get("products"),
        "sources": structured.get("sources"),
        "structuredOutput": structured,
    }
    return answer, data


async def _read_ui_message_stream_to_text(response: httpx.Response) -> str:
    content_type = response.headers.get("content-type", "")
    if "application/json" in content_type:
        payload = response.json()
        if isinstance(payload.get("answer"), str):
            return payload["answer"]
        raise ValueError(payload.get("message") or "Ollie returned JSON without answer")

    text_parts: list[str] = []
    buffer = ""

    async for chunk in response.aiter_bytes():
        buffer += chunk.decode("utf-8", errors="replace")
        while "\n" in buffer:
            line, buffer = buffer.split("\n", 1)
            line = line.strip()
            if not line or line.startswith(":"):
                continue
            payload = line
            if payload.lower().startswith("data:"):
                payload = payload[5:].strip()
            if payload.startswith("0:"):
                try:
                    text_parts.append(json.loads(payload[2:]))
                except json.JSONDecodeError:
                    pass

    if buffer.strip():
        line = buffer.strip()
        if line.startswith("0:"):
            try:
                text_parts.append(json.loads(line[2:]))
            except json.JSONDecodeError:
                pass

    text = "".join(text_parts)
    if not text.strip():
        raise ValueError("Ollie stream: no text extracted")
    return text


class OllieClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.timeout = self.settings.ollie_timeout
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _request_url(self) -> str | None:
        if self.settings.ollie_api_url:
            return self.settings.ollie_api_url.rstrip("/")

        base = (self.settings.ollie_base_url or "").rstrip("/")
        if not base:
            return None

        mode = self.settings.ollie_chat_mode
        path = f"{AGENTS_API_PREFIX}/{self.settings.ollie_agent}/{mode}"
        return urljoin(f"{base}/", path.lstrip("/"))

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "X-Tenant": self.settings.ollie_tenant,
        }
        if self.settings.ollie_api_key:
            headers["X-API-Key"] = self.settings.ollie_api_key
        return headers

    async def search(self, query: str, thread_id: str = "product-agent") -> OllieResult:
        del thread_id  # Expert Agents API is stateless; supervisor owns conversation state.

        url = self._request_url()
        if not url:
            logger.warning("ollie_client.no_url")
            return OllieResult(found=False, answer="", data={})

        if not self.settings.ollie_api_key:
            logger.warning("ollie_client.no_api_key")
            return OllieResult(found=False, answer="", data={"error": "missing_api_key"})

        cached = ollie_cache.get("ollie", query)
        if cached is not None:
            logger.info("ollie_client.cache_hit", query=query)
            return cached

        body = {"message": query}

        try:
            client = await self._get_client()
            response = await client.post(
                url,
                headers=self._headers(),
                json=body,
            )
            response.raise_for_status()

            if self.settings.ollie_chat_mode == "stream":
                answer = await _read_ui_message_stream_to_text(response)
                data = {"answer": answer, "products": None, "sources": None}
            else:
                payload = response.json()
                answer, data = _parse_complete_payload(payload)
                if not answer:
                    answer = "Ollie did not return an answer."

            products = data.get("products")
            product_ids = products if isinstance(products, list) else None
            found = _detect_found(answer, product_ids)
            result = OllieResult(found=found, answer=answer, data=data)
            ollie_cache.set("ollie", query, result)
            return result
        except httpx.TimeoutException as exc:
            logger.warning("ollie_client.timeout", error=str(exc))
            return OllieResult(found=False, answer="", data={"error": "timeout"})
        except Exception as exc:
            logger.error("ollie_client.error", error=str(exc))
            return OllieResult(found=False, answer="", data={"error": str(exc)})


def simplify_product_query(query: str) -> str:
    """Strip common purchase-intent words (ported from Supervisor)."""
    simplified = re.sub(
        r"\b(comprar|melhores|preço|preços|em Portugal|Portugal)\b",
        "",
        query,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", simplified).strip() or query
