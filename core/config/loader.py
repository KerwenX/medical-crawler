"""YAML configuration loader."""

from __future__ import annotations

from pathlib import Path
from typing import TypeVar

import yaml

from core.config.site_config import GlobalConfig, SiteConfig

T = TypeVar("T", SiteConfig, GlobalConfig)


class ConfigLoader:
    """Load and validate YAML configurations."""

    _CONFIG_DIR: Path = Path(__file__).resolve().parent.parent.parent / "configs"

    @classmethod
    def set_config_dir(cls, path: Path) -> None:
        cls._CONFIG_DIR = path

    @classmethod
    def load_site(cls, site_name: str) -> SiteConfig:
        """Load a site configuration by name."""
        path = cls._CONFIG_DIR / "sites.yaml"
        if not path.exists():
            raise FileNotFoundError(f"Site config not found: {path}")

        data = cls._read_yaml(path)
        sites = data.get("sites", {})
        if site_name not in sites:
            available = list(sites.keys())
            raise KeyError(
                f"Site '{site_name}' not found in config. Available: {available}"
            )

        cfg = sites[site_name]
        cfg["name"] = site_name
        return SiteConfig.model_validate(cfg)

    @classmethod
    def load_global(cls) -> GlobalConfig:
        """Load global crawl configuration."""
        path = cls._CONFIG_DIR / "crawl.yaml"
        if not path.exists():
            return GlobalConfig()  # use defaults
        data = cls._read_yaml(path)
        return GlobalConfig.model_validate(data)

    @classmethod
    def list_sites(cls) -> list[str]:
        """List all available site names."""
        path = cls._CONFIG_DIR / "sites.yaml"
        if not path.exists():
            return []
        data = cls._read_yaml(path)
        return list(data.get("sites", {}).keys())

    @staticmethod
    def _read_yaml(path: Path) -> dict:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
