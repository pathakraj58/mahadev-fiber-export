"""Typed application configuration loaded from environment variables."""
from functools import lru_cache
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Runtime settings. Secrets must be injected through environment variables."""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    service_name: str = "Mahadev Fiber API"
    environment: str = "development"
    database_url: SecretStr | None = None
    api_token: SecretStr | None = None

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings for the current process."""
    return Settings()
