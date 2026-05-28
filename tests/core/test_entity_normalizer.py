"""Tests for entity_normalizer — name normalization and lookup keys."""

from core.extractor.entity_normalizer import (
    normalize_name, make_lookup_key, normalize_pinyin, name_distance,
)


class TestNormalizeName:
    def test_trims_whitespace(self):
        assert normalize_name("  高血压  ") == "高血压"

    def test_removes_inner_spaces(self):
        assert normalize_name("高 血压") == "高血压"

    def test_empty_input(self):
        assert normalize_name("") == ""
        assert normalize_name(None) == ""


class TestMakeLookupKey:
    def test_lowercases(self):
        assert make_lookup_key("ABCD") == "abcd"

    def test_normalized(self):
        assert make_lookup_key("高 血压") == "高血压"


class TestNormalizePinyin:
    def test_normalizes(self):
        assert normalize_pinyin("GaoXueYa ") == "gaoxueya"

    def test_empty(self):
        assert normalize_pinyin("") == ""


class TestNameDistance:
    def test_identical_names(self):
        assert name_distance("高血压", "高血压") == 1.0

    def test_different_casing(self):
        assert name_distance("ABC", "abc") == 1.0

    def test_different_names(self):
        assert name_distance("高血压", "糖尿病") < 1.0

    def test_substring_match(self):
        # One is substring of another → 0.9
        assert name_distance("高血压", "高血压症") == 0.9

    def test_empty_inputs(self):
        assert name_distance("", "test") == 0.0
        assert name_distance("test", "") == 0.0
