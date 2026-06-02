"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    port: int = 8040

    # LLM
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    llm_provider: Literal["anthropic", "openai", "azure"] = "anthropic"
    llm_model: str = "claude-sonnet-4-20250514"
    llm_fast_model: str = "claude-haiku-4-5-20251001"
    llm_quality_model: str = "claude-sonnet-4-20250514"

    # Azure OpenAI (optional — used when LLM_PROVIDER=azure)
    azure_openai_resource_name: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = "2024-12-01-preview"
    azure_openai_deployment_fast: str = ""
    azure_openai_deployment_strong: str = ""

    # Ollie (Expert Agents API — product-advisor-agent)
    ollie_base_url: str = ""
    ollie_api_url: str = ""  # optional full POST URL override
    ollie_api_key: str = ""
    ollie_agent: str = "product-advisor-agent"
    ollie_chat_mode: Literal["complete", "stream"] = "complete"
    ollie_tenant: str = "decoproteste"

    # Exa
    exa_api_key: str = ""
    exa_search_url: str = "https://api.exa.ai/search"
    exa_include_domains: str = "amazon.es,worten.pt,worten.com"

    # EPREL vector store API
    eprel_api_url: str = ""
    vectorstore_api_key: str = ""
    mock_eprel_found: bool = False

    # GFK SQL Server
    gfk_db_url: str = ""
    gfk_db_host: str = ""
    gfk_db_port: int = 1433
    gfk_db_name: str = ""
    gfk_db_user: str = ""
    gfk_db_password: str = ""
    mock_gfk_found: bool = False

    # Affiliates DB
    affiliates_db_url: str = ""
    affiliates_data_dir: Path = Field(default=Path("../data/affiliates"))

    # Observability
    log_level: str = "INFO"
    langsmith_api_key: str = ""
    langsmith_project: str = "product-agent"

    # Per-source HTTP timeouts (seconds)
    ollie_timeout: float = 2.0
    vectorstore_timeout: float = 3.0
    exa_timeout: float = 3.0
    affiliates_timeout: float = 2.0

    # Cache
    cache_ttl_seconds: int = 3600

    # Legacy generic timeout (GFK SQL, fallback)
    http_timeout: float = 30.0
    sql_timeout: float = 30.0

    @property
    def azure_openai_endpoint(self) -> str | None:
        if not self.azure_openai_resource_name:
            return None
        return f"https://{self.azure_openai_resource_name}.openai.azure.com/"

    @property
    def exa_domains_list(self) -> list[str]:
        return [d.strip() for d in self.exa_include_domains.split(",") if d.strip()]

    @property
    def gfk_connection_url(self) -> str | None:
        if self.gfk_db_url:
            return self.gfk_db_url
        if self.gfk_db_host and self.gfk_db_name and self.gfk_db_user:
            password = self.gfk_db_password or ""
            return (
                f"mssql+pyodbc://{self.gfk_db_user}:{password}"
                f"@{self.gfk_db_host}:{self.gfk_db_port}/{self.gfk_db_name}"
                f"?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
            )
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
