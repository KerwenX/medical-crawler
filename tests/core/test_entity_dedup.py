"""Tests for EntityDedup — within-site entity deduplication."""

from core.dedup.entity_dedup import EntityDedup


class TestEntityDedup:
    def setup_method(self):
        self.dedup = EntityDedup()

    def test_first_entity_is_new(self):
        assert self.dedup.is_new("高血压") is True

    def test_duplicate_name_returns_false(self):
        self.dedup.is_new("高血压")
        assert self.dedup.is_new("高血压") is False

    def test_alias_match_returns_false(self):
        self.dedup.is_new("高血压", aliases=["hypertension"])
        assert self.dedup.is_new("hypertension") is False
        assert self.dedup.is_new("HYpertension") is False

    def test_different_names_are_new(self):
        self.dedup.is_new("高血压")
        assert self.dedup.is_new("糖尿病") is True

    def test_mark_seen_without_checking(self):
        self.dedup.mark_seen("高血压")
        assert self.dedup.is_new("高血压") is False

    def test_size_tracks_unique_keys(self):
        self.dedup.is_new("高血压", aliases=["HP"])
        # 高血压 and HP are two keys
        assert self.dedup.size >= 2

    def test_duplicate_count(self):
        self.dedup.is_new("高血压")
        self.dedup.is_new("高血压")
        self.dedup.is_new("高血压")
        assert self.dedup.duplicates == 2

    def test_case_insensitive(self):
        self.dedup.is_new("ABC")
        assert self.dedup.is_new("abc") is False
