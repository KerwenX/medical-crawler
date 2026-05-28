"""Tests for ConfigLoader — YAML config loading and validation."""

import json
from pathlib import Path

import pytest

from core.config.loader import ConfigLoader
from core.config.site_config import GlobalConfig, SiteConfig


class TestLoadSite:
    def test_loads_valid_site(self, config_dir: Path):
        ConfigLoader.set_config_dir(config_dir)
        cfg = ConfigLoader.load_site("test_site")
        assert cfg.name == "test_site"
        assert cfg.base_url == "https://example.com"
        assert "https://example.com/index" in cfg.seed_urls

    def test_site_not_found(self, config_dir: Path):
        ConfigLoader.set_config_dir(config_dir)
        with pytest.raises(KeyError, match="nonexistent"):
            ConfigLoader.load_site("nonexistent")

    def test_list_sites(self, config_dir: Path):
        ConfigLoader.set_config_dir(config_dir)
        sites = ConfigLoader.list_sites()
        assert "test_site" in sites

    def test_no_config_file_returns_empty(self, tmp_path: Path):
        ConfigLoader.set_config_dir(tmp_path)
        assert ConfigLoader.list_sites() == []


class TestLoadGlobal:
    def test_loads_global_config(self, config_dir: Path):
        ConfigLoader.set_config_dir(config_dir)
        cfg = ConfigLoader.load_global()
        assert cfg.output_root == "outputs"
        assert cfg.log_level == "DEBUG"

    def test_defaults_when_no_config(self, tmp_path: Path):
        ConfigLoader.set_config_dir(tmp_path)
        cfg = ConfigLoader.load_global()
        assert cfg.headless is True
        assert cfg.default_rate_limit == 1.0
