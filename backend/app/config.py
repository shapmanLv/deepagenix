from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DEEPAGENIX_", extra="ignore")

    database_url: str = Field(min_length=1)
    app_origin: str = Field(min_length=1)
    cookie_secure: bool = True
    credential_key: str | None = None
    model_allowed_private_cidrs: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
