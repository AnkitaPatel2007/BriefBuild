from functools import lru_cache
from pydantic import BaseModel, Field
import os


class Settings(BaseModel):
    provider: str = Field(default="fixture")
    openai_api_key: str | None = Field(default=None)
    openai_base_url: str = Field(default="https://api.openai.com/v1")
    openai_model: str = Field(default="gpt-4o-mini")
    vague_terms: tuple[str, ...] = Field(
        default=("modern", "quickly", "simple", "user-friendly", "asap", "all the necessary features")
    )


@lru_cache
def get_settings() -> Settings:
    api_key = os.getenv("OPENAI_API_KEY")
    configured_provider = os.getenv("BRIEFREADY_PROVIDER")
    provider = (
        configured_provider.strip().lower()
        if configured_provider and configured_provider.strip()
        else "openai" if api_key else "fixture"
    )
    configured_terms = os.getenv("BRIEFREADY_VAGUE_TERMS")
    vague_terms = (
        tuple(term.strip() for term in configured_terms.split(",") if term.strip())
        if configured_terms
        else Settings.model_fields["vague_terms"].default
    )
    return Settings(
        provider=provider,
        openai_api_key=api_key,
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        vague_terms=vague_terms,
    )
