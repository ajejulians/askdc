"""
Centralized settings via pydantic-settings BaseSettings.

All values are loaded from environment variables or .env file.
@lru_cache ensures a single Settings instance per process.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "ASKDC"
    app_env: str = "development"
    app_host: str = "0.0.0.0"  # noqa: S104
    app_port: int = 8000
    app_reload: bool = False
    app_workers: int = 1
    log_level: str = "INFO"
    log_format: str = "console"

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://askdc:askdc_secret@localhost:5433/askdc"
    )
    db_pool_min_size: int = 5
    db_pool_max_size: int = 20
    db_pool_timeout: int = 30
    db_pool_recycle: int = 3600
    db_echo: bool = False

    # NVIDIA NIM
    nvidia_api_key: str = Field(default=...)  # Required — no default
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_model: str = "meta/llama-3.3-70b-instruct"
    nvidia_max_tokens: int = 2048
    nvidia_temperature: float = 0.2
    nvidia_max_rpm: int = 10
    nvidia_retry_max: int = 3
    nvidia_retry_wait_min: int = 1
    nvidia_retry_wait_max: int = 60

    # DataCenter Adapter
    datacenter_mode: str = "mock"
    dc_api_base_url: str = ""
    dc_api_key: str = ""
    dc_api_timeout: int = 30
    dc_api_max_retries: int = 3

    # Session
    session_ttl_seconds: int = 1800
    session_max_history: int = 20

    # Rate Limiting
    rate_limit_chat: str = "20/minute"
    rate_limit_global: str = "200/minute"

    # CORS
    cors_origins: list[str] = ["http://localhost:8000"]

    @field_validator("app_env")
    @classmethod
    def validate_env(cls, v: str) -> str:
        allowed = {"development", "staging", "production"}
        if v not in allowed:
            raise ValueError(f"app_env must be one of {allowed}")
        return v

    @field_validator("datacenter_mode")
    @classmethod
    def validate_dc_mode(cls, v: str) -> str:
        if v not in {"mock", "real"}:
            raise ValueError("datacenter_mode must be 'mock' or 'real'")
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings: Settings = get_settings()
