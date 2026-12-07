"""Typed application configuration loaded from environment variables."""
from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def _secret(*env_names: str) -> SecretStr | None:
    """Declare an optional secret that may be read from several env var names."""
    return Field(default=None, validation_alias=AliasChoices(*env_names))


class Settings(BaseSettings):
    """Runtime settings. Secrets must be injected through environment variables.

    Provider API keys are only ever read on the server. They are never returned by
    any endpoint and are never sent to the dashboard.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)
    service_name: str = "Mahadev Fiber API"
    environment: str = "development"
    database_url: SecretStr | None = None
    api_token: SecretStr | None = None

    # AI provider credentials (server-side only).
    openai_api_key: SecretStr | None = _secret("openai_api_key", "OPENAI_API_KEY")
    anthropic_api_key: SecretStr | None = _secret("anthropic_api_key", "ANTHROPIC_API_KEY")
    gemini_api_key: SecretStr | None = _secret(
        "gemini_api_key", "GEMINI_API_KEY", "GOOGLE_API_KEY"
    )
    moonshot_api_key: SecretStr | None = _secret(
        "moonshot_api_key", "MOONSHOT_API_KEY", "KIMI_API_KEY"
    )
    xai_api_key: SecretStr | None = _secret("xai_api_key", "XAI_API_KEY")
    perplexity_api_key: SecretStr | None = _secret(
        "perplexity_api_key", "PERPLEXITY_API_KEY", "PPLX_API_KEY"
    )

    # Optional comma-separated model list overrides; the first entry is the default.
    openai_models: str | None = None
    anthropic_models: str | None = None
    gemini_models: str | None = None
    moonshot_models: str | None = None
    xai_models: str | None = None
    perplexity_models: str | None = None

    # Cost and latency guard rails.
    ai_request_timeout_seconds: float = Field(default=90.0, gt=0, le=800)
    ai_max_output_tokens: int = Field(default=2048, gt=0, le=32000)
    ai_max_providers_per_request: int = Field(default=6, gt=0, le=12)
    ai_persist_runs: bool = True


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings for the current process."""
    return Settings()
