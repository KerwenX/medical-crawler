"""Tests for UrlDedup — URL canonicalization and dedup."""

import pytest
from pathlib import Path

from core.queue.dedup import UrlDedup


class TestCanonicalize:
    def setup_method(self):
        self.dedup = UrlDedup()

    def test_strips_utm_params(self):
        url = "https://example.com/page?utm_source=google&foo=bar"
        result = self.dedup.canonicalize(url)
        assert "utm_source" not in result
        assert "foo=bar" in result

    def test_strips_spm_params(self):
        url = "https://example.com/page?spm=123&valid=1"
        result = self.dedup.canonicalize(url)
        assert "spm" not in result
        assert "valid=1" in result

    def test_strips_tracking_params(self):
        url = (
            "https://example.com/page?a=1&utm_campaign=launch&ref=home&"
            "from=email&fbclid=abc&r=redirect"
        )
        result = self.dedup.canonicalize(url)
        for param in ("utm_campaign", "ref", "from", "fbclid", "r"):
            assert param not in result
        assert "a=1" in result

    def test_removes_fragment(self):
        url = "https://example.com/page#section1"
        result = self.dedup.canonicalize(url)
        assert "#" not in result

    def test_strips_www_prefix(self):
        result = self.dedup.canonicalize("https://www.example.com/page")
        assert "www." not in result
        assert "example.com" in result

    def test_lowercase_host(self):
        result = self.dedup.canonicalize("https://EXAMPLE.COM/Page")
        assert "example.com" in result

    def test_trailing_slash_removed(self):
        result = self.dedup.canonicalize("https://example.com/page/")
        assert result.endswith("/page")

    def test_root_preserves_trailing_slash(self):
        result = self.dedup.canonicalize("https://example.com/")
        assert result == "https://example.com/"

    def test_trailing_hash_removed(self):
        result = self.dedup.canonicalize("https://example.com/page#")
        assert not result.endswith("#")

    def test_empty_query_params_discarded(self):
        result = self.dedup.canonicalize("https://example.com/page?a")
        assert result == "https://example.com/page"


class TestIsNew:
    def test_first_seen_returns_true(self):
        dedup = UrlDedup()
        assert dedup.is_new("https://example.com/foo") is True

    def test_duplicate_returns_false(self):
        dedup = UrlDedup()
        dedup.is_new("https://example.com/foo")
        assert dedup.is_new("https://example.com/foo") is False

    def test_different_tracking_params_same_url(self):
        dedup = UrlDedup()
        dedup.is_new("https://example.com/foo?a=1&utm_source=x")
        assert dedup.is_new("https://example.com/foo?a=1&utm_source=y") is False

    def test_www_vs_non_www_are_same(self):
        dedup = UrlDedup()
        assert dedup.is_new("https://www.example.com/page") is True
        assert dedup.is_new("https://example.com/page") is False

    def test_http_vs_https_are_different(self):
        dedup = UrlDedup()
        assert dedup.is_new("http://example.com/page") is True
        assert dedup.is_new("https://example.com/page") is True

    def test_fragment_ignored(self):
        dedup = UrlDedup()
        assert dedup.is_new("https://example.com/page#a") is True
        assert dedup.is_new("https://example.com/page#b") is False


class TestPersistence:
    def test_save_and_restore(self, tmp_path: Path):
        dedup = UrlDedup()
        urls = [
            "https://example.com/a",
            "https://example.com/b",
            "https://example.com/c",
        ]
        for u in urls:
            dedup.mark_seen(u)

        path = tmp_path / "seen_urls.txt"
        dedup.persist(path)

        restored = UrlDedup.restore(path)
        assert len(restored) == 3
        for u in urls:
            assert not restored.is_new(u)

    def test_restore_empty_file(self, tmp_path: Path):
        path = tmp_path / "empty.txt"
        path.write_text("")
        restored = UrlDedup.restore(path)
        assert len(restored) == 0
