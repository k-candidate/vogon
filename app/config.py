from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    model_name: str = Field("ollama_chat/qwen2.5:3b", alias="MODEL_NAME")
    ollama_base_url: str = Field("http://llm:11434", alias="OLLAMA_BASE_URL")
    max_concurrency: int = Field(1, ge=1, le=64, alias="MAX_CONCURRENCY")
    request_timeout_seconds: float = Field(30, gt=0, alias="REQUEST_TIMEOUT_SECONDS")
    max_document_bytes: int = Field(1_000_000, ge=1_000, alias="MAX_DOCUMENT_BYTES")


@lru_cache
def get_settings() -> Settings:
    return Settings()
