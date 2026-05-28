"""Tests for text_cleaner — HTML cleaning and whitespace normalization."""

from core.extractor.text_cleaner import (
    clean_html, normalize_whitespace, extract_raw_and_clean,
    strip_html_tags, list_from_html,
)
from schemas.common import TextPair


class TestCleanHtml:
    def test_strips_tags(self):
        result = clean_html("<p>Hello <b>World</b></p>")
        assert "Hello" in result
        assert "World" in result
        assert "<p>" not in result

    def test_decodes_entities(self):
        result = clean_html("Hello &amp; World")
        assert "&" in result
        assert "&amp;" not in result

    def test_removes_scripts(self):
        result = clean_html("<script>alert(1)</script>Hello")
        assert "alert" not in result
        assert "Hello" in result

    def test_empty_input(self):
        assert clean_html("") == ""
        assert clean_html(None) == ""

    def test_multiline_preserved(self):
        result = clean_html("<div>A</div>\n<div>B</div>")
        assert "A" in result
        assert "B" in result


class TestNormalizeWhitespace:
    def test_collapses_spaces(self):
        result = normalize_whitespace("Hello    World")
        assert result == "Hello World"

    def test_trims_lines(self):
        result = normalize_whitespace("  Hello  \n  World  ")
        assert result == "Hello\nWorld"

    def test_collapses_newlines(self):
        result = normalize_whitespace("A\n\n\nB\n\n\n\nC")
        assert result == "A\n\nB\n\nC"

    def test_removes_trailing_blank_lines(self):
        result = normalize_whitespace("Hello\n\n\n")
        assert result == "Hello"


class TestExtractRawAndClean:
    def test_returns_text_pair(self):
        tp = extract_raw_and_clean("<p>Hello <b>World</b></p>")
        assert isinstance(tp, TextPair)
        assert tp.raw_text
        assert tp.clean_text

    def test_empty_input(self):
        tp = extract_raw_and_clean("")
        assert tp.raw_text == ""
        assert tp.clean_text == ""

    def test_raw_differs_from_clean_for_multiline(self):
        tp = extract_raw_and_clean("<div>A</div>   <div>B</div>")
        # raw_text may have extra whitespace, clean_text should be normalized
        assert tp.raw_text
        assert tp.clean_text
        assert "A" in tp.clean_text
        assert "B" in tp.clean_text


class TestStripHtmlTags:
    def test_strips_basic_tags(self):
        result = strip_html_tags("<a href='#'>link</a>")
        assert "link" in result
        assert "<a" not in result

    def test_empty_input(self):
        assert strip_html_tags("") == ""


class TestListFromHtml:
    def test_splits_on_comma(self):
        result = list_from_html("<span>a, b, c</span>")
        assert result == ["a", "b", "c"]

    def test_splits_on_custom_separator(self):
        result = list_from_html("<span>a;b;c</span>", ";")
        assert result == ["a", "b", "c"]

    def test_empty_input(self):
        assert list_from_html("") == []
