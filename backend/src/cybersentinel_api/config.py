"""Configuration construction helpers."""

from functools import lru_cache

from cybersentinel_api.settings import Settings


@lru_cache
def get_settings() -> Settings:
    """Return the single validated settings instance for this process."""
    return Settings()
