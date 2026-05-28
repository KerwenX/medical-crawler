"""Site and global configuration Pydantic models."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from schemas.common import PageTypeEnum


class BfsConfig(BaseModel):
    enabled: bool = True
    max_depth: int = 2
    max_urls_per_seed: int = 500


class SiteConfig(BaseModel):
    """Per-site configuration."""
    name: str
    base_url: str
    seed_urls: list[str] = Field(default_factory=list)
    allowed_domains: list[str] = Field(default_factory=list)
    allow_patterns: list[str] = Field(default_factory=list)
    deny_patterns: list[str] = Field(default_factory=list)
    rate_limit: float = 1.0  # requests per second
    max_concurrency: int = 4  # set to "auto" in YAML for hardware-based value
    bfs: BfsConfig = Field(default_factory=BfsConfig)
    request_timeout_ms: int = 30000
    wait_selector: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    page_type_patterns: dict[str, list[str]] = Field(default_factory=dict)
    entity_types: list[str] = Field(default_factory=list)
    playwright: bool = True

    @field_validator("max_concurrency", mode="before")
    @classmethod
    def _resolve_max_concurrency(cls, v: object) -> int:
        """Resolve 'auto' / 'conservative' to a hardware-based concurrency value."""
        if isinstance(v, str):
            mode = v.strip().lower()
            if mode in ("auto", "conservative"):
                from core.config.hardware import suggest_concurrency
                return suggest_concurrency(mode=mode)
        return int(v)


class GlobalConfig(BaseModel):
    """Global crawl configuration."""
    output_root: str = "outputs"
    max_total_urls: int | None = None
    checkpoint_interval_seconds: int = 30
    checkpoint_interval_urls: int = 50
    log_level: str = "INFO"
    headless: bool = True
    browser_type: str = "chromium"
    default_rate_limit: float = 1.0
    default_max_concurrency: int = 4
    default_request_timeout_ms: int = 30000
