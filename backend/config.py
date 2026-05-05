"""Application settings loaded from `.env` via pydantic-settings."""

from __future__ import annotations

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    anthropic_api_key: str | None = None
    gemini_api_key: str | None = None
    llm_model: str = "claude-opus-4-7"
    log_level: str = "INFO"
    loopguard_env: Literal["dev", "demo", "prod"] = "dev"
    loopguard_api_key: str | None = None
    loopguard_api_key_header_name: str = "X-LoopGuard-API-Key"


settings = Settings()
