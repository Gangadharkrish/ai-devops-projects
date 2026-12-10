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
    openrouter_model: str = ""
    kubeconfig_path: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them everywhere."""
    return Settings()
