"""Shared pytest fixtures for core tests."""

import json
import tempfile
from pathlib import Path
from typing import Generator

import pytest

from core.config.loader import ConfigLoader
from core.config.site_config import GlobalConfig, SiteConfig
from schemas.common import (
    FetchedPage, PageTypeEnum, UrlItem, RunState, FetchResult,
)


@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    with tempfile.TemporaryDirectory() as td:
        yield Path(td)


@pytest.fixture
def config_dir(temp_dir: Path) -> Path:
    """Create a temp config directory with valid YAML files."""
    sites_yaml = temp_dir / "sites.yaml"
    sites_yaml.write_text(
        json.dumps({
            "sites": {
                "test_site": {
                    "base_url": "https://example.com",
                    "seed_urls": ["https://example.com/index"],
                    "allowed_domains": ["example.com"],
                    "rate_limit": 1.0,
                    "max_concurrency": 2,
                    "request_timeout_ms": 10000,
                    "playwright": True,
                }
            }
        }),
        encoding="utf-8",
    )
    crawl_yaml = temp_dir / "crawl.yaml"
    crawl_yaml.write_text(
        json.dumps({
            "output_root": "outputs",
            "log_level": "DEBUG",
        }),
        encoding="utf-8",
    )
    return temp_dir


@pytest.fixture
def sample_site_config() -> SiteConfig:
    return SiteConfig(
        name="test",
        base_url="https://example.com",
        seed_urls=["https://example.com/index"],
        allowed_domains=["example.com"],
    )


@pytest.fixture
def sample_url_items() -> list[UrlItem]:
    return [
        UrlItem(url="https://example.com/disease/1", page_type=PageTypeEnum.DISEASE_DETAIL, priority=0),
        UrlItem(url="https://example.com/disease/2", page_type=PageTypeEnum.DISEASE_DETAIL, priority=0),
        UrlItem(url="https://example.com/list", page_type=PageTypeEnum.LIST, priority=1),
        UrlItem(url="https://example.com/search?q=test", page_type=PageTypeEnum.SEARCH, priority=4),
        UrlItem(url="https://example.com/invalid", page_type=PageTypeEnum.INVALID, priority=9),
    ]


@pytest.fixture
def sample_fetched_page() -> FetchedPage:
    return FetchedPage(
        url="https://example.com/disease/1",
        final_url="https://example.com/disease/1",
        title="高血压 - 疾病百科",
        html="""
        <html>
        <head><title>高血压 - 疾病百科</title></head>
        <body>
        <nav class="breadcrumb"><a href="/">首页</a> > <a href="/disease/">疾病</a> > 高血压</nav>
        <h1>高血压</h1>
        <div class="disease-summary">高血压是一种常见的慢性疾病</div>
        <div class="disease-cause">遗传、高盐饮食、肥胖、压力</div>
        <div class="disease-symptom">头痛、头晕、心悸、耳鸣</div>
        <script type="application/ld+json">{"@type": "MedicalCondition", "name": "高血压"}</script>
        </body></html>
        """,
        status_code=200,
        detected_page_type=PageTypeEnum.DISEASE_DETAIL,
    )
