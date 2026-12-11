"""Application settings, loaded from environment variables (and a local .env file)."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "ai-kubernetes-agent"
    log_level: str = "INFO"

    # Comma-separated list, e.g. "http://localhost:3000,https://my-app.com"
    cors_origins: str = "http://localhost:3000"

    # SecretStr hides the value when printed or logged
    openrouter_api_key: SecretStr = SecretStr("")
    # Comma-separated list of models, tried in order (fallback on 429/5xx/timeout)
    openrouter_model: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    # Seconds to wait for ONE model to answer (free reasoning models can be slow)
    openrouter_timeout_seconds: float = 90.0
    kubeconfig_path: str = ""

    # Investigation history (SQLite file, relative to the working directory)
    database_url: str = "sqlite:///data/investigations.db"
    # Label saved in history when the client doesn't send ?cluster= (the kind context name)
    cluster_name: str = "kind-ai-agent"

    @property
    def openrouter_model_list(self) -> list[str]:
        return [model.strip() for model in self.openrouter_model.split(",") if model.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them everywhere."""
    return Settings()
