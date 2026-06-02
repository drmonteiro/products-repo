"""FastAPI application entry point."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agent.agent import run_agent, run_agent_stream
from app.graph.graph import get_graph
from app.logging_config import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_graph()
    logger.info("app.startup", message="Product agent graph compiled")
    yield
    logger.info("app.shutdown")


app = FastAPI(title="Product Agent", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, description="User product question")


class QueryResponse(BaseModel):
    response: str
    source: str
    affiliate_links: list[dict]
    reviews: list[dict] = Field(default_factory=list)
    has_reviews: bool
    latency_ms: int
    steps: list[str] = Field(default_factory=list, description="Progress log steps")


@app.get("/")
async def root():
    return {
        "service": "Product Agent",
        "version": "2.0.0",
        "docs": "/docs",
        "endpoints": {
            "health": "GET /health",
            "ask": "POST /ask",
            "ask_stream": "POST /ask/stream",
        },
    }


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/ask", response_model=QueryResponse)
async def ask_product(request: QueryRequest):
    start = time.time()
    result = await run_agent(request.query)
    latency = int((time.time() - start) * 1000)

    return QueryResponse(
        response=result["final_response"],
        source=result.get("source") or "unknown",
        affiliate_links=result.get("affiliate_links") or [],
        reviews=result.get("reviews") or [],
        has_reviews=len(result.get("reviews") or []) > 0,
        latency_ms=latency,
        steps=result.get("progress_logs") or [],
    )


@app.post("/ask/stream")
async def ask_product_stream(request: QueryRequest):
    """Progressive response via Server-Sent Events."""
    return StreamingResponse(
        run_agent_stream(request.query),
        media_type="text/event-stream",
    )
