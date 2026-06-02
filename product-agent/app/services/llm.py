"""LLM factory — fast model for decisions, quality model for responses."""

from __future__ import annotations

from langchain_anthropic import ChatAnthropic
from langchain_openai import AzureChatOpenAI, ChatOpenAI

from app.config import get_settings


def _azure_llm(deployment: str, *, temperature: float):
    settings = get_settings()
    endpoint = settings.azure_openai_endpoint
    if not endpoint or not settings.azure_openai_api_key or not deployment:
        return None
    return AzureChatOpenAI(
        azure_endpoint=endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_api_version,
        azure_deployment=deployment,
        temperature=temperature,
    )


def get_fast_llm():
    """Fast model for tool routing and simple classifications."""
    settings = get_settings()
    if settings.llm_provider == "azure":
        deployment = settings.azure_openai_deployment_fast or settings.azure_openai_deployment_strong
        return _azure_llm(deployment, temperature=0)
    if settings.llm_provider == "openai":
        if not settings.openai_api_key:
            return None
        return ChatOpenAI(
            model=settings.llm_fast_model,
            api_key=settings.openai_api_key,
            temperature=0,
        )
    if not settings.anthropic_api_key:
        return None
    return ChatAnthropic(
        model=settings.llm_fast_model,
        api_key=settings.anthropic_api_key,
        temperature=0,
    )


def get_quality_llm():
    """Quality model for final user-facing responses."""
    settings = get_settings()
    if settings.llm_provider == "azure":
        deployment = settings.azure_openai_deployment_strong or settings.azure_openai_deployment_fast
        return _azure_llm(deployment, temperature=0.3)
    if settings.llm_provider == "openai":
        if not settings.openai_api_key:
            return None
        return ChatOpenAI(
            model=settings.llm_quality_model,
            api_key=settings.openai_api_key,
            temperature=0.3,
        )
    if not settings.anthropic_api_key:
        return None
    return ChatAnthropic(
        model=settings.llm_quality_model,
        api_key=settings.anthropic_api_key,
        temperature=0.3,
    )
