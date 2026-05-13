"""Typed settings."""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")

    database_url: str = "sqlite:///./data/agent.db"

    # planner llm: test (keyless) | openai | anthropic | ollama
    llm_provider: Literal["openai", "anthropic", "ollama", "test"] = "test"
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    ollama_host: str = "http://localhost:11434"
    planner_model: str = "gpt-4o-mini"

    sandbox_dir: str = "./sandbox"
    csv_path: str = "./data/sales.csv"

    # per-(user, tool) rate limit within the window
    rate_limit_per_min: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
