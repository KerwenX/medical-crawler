"""Tests for PageTypeDetector — multi-signal page type classification."""

from bs4 import BeautifulSoup

from schemas.common import FetchedPage, PageTypeEnum
from core.parser.page_type_detector import PageTypeDetector


class TestDetectFromUrl:
    def test_matches_url_pattern(self):
        detector = PageTypeDetector({
            "DISEASE_DETAIL": [r"/disease/\d+"],
            "LIST": [r"/list"],
        })
        page = FetchedPage(
            url="https://example.com/disease/123",
            final_url="https://example.com/disease/123",
            title="Test",
            html="<html><head><title>Test</title></head><body></body></html>",
            status_code=200,
        )
        result = detector.detect(page)
        assert result == PageTypeEnum.DISEASE_DETAIL

    def test_no_url_match_uses_other_signals(self):
        detector = PageTypeDetector()
        page = FetchedPage(
            url="https://example.com/unknown-page",
            final_url="https://example.com/unknown-page",
            title="登录",
            html="""
            <html><head><title>登录</title></head>
            <body><h1>用户登录</h1>
            <div class="login-form"><input type="text" name="username"></div>
            </body></html>
            """,
            status_code=200,
        )
        result = detector.detect(page)
        # Title or DOM should detect as INVALID
        assert result == PageTypeEnum.INVALID or result == PageTypeEnum.UNKNOWN


class TestDetectFromTitle:
    def test_detects_disease_from_title(self):
        detector = PageTypeDetector()
        page = FetchedPage(
            url="https://example.com/anything",
            final_url="https://example.com/anything",
            title="高血压 - 疾病百科",
            html="<html><head><title>高血压 - 疾病百科</title></head><body></body></html>",
            status_code=200,
        )
        result = detector.detect(page)
        assert result == PageTypeEnum.DISEASE_DETAIL

    def test_detects_drug_from_title(self):
        detector = PageTypeDetector()
        page = FetchedPage(
            url="https://example.com/drug",
            final_url="https://example.com/drug",
            title="阿莫西林 - 药品详情",
            html="<html><head><title>阿莫西林 - 药品详情</title></head><body></body></html>",
            status_code=200,
        )
        result = detector.detect(page)
        assert result == PageTypeEnum.DRUG_DETAIL


class TestDetectFromDom:
    def test_detects_from_css_classes(self):
        detector = PageTypeDetector()
        page = FetchedPage(
            url="https://example.com/page",
            final_url="https://example.com/page",
            title="Some Page",
            html="""
            <html><head><title>Some Page</title></head>
            <body><div class="disease-summary">Content</div></body></html>
            """,
            status_code=200,
        )
        result = detector.detect(page)
        assert result == PageTypeEnum.DISEASE_DETAIL

    def test_detects_login_page(self):
        detector = PageTypeDetector()
        page = FetchedPage(
            url="https://example.com/login",
            final_url="https://example.com/login",
            title="Login",
            html="""
            <html><head><title>Login</title></head>
            <body><form class="login-form"><input name="password"></form></body></html>
            """,
            status_code=200,
        )
        result = detector.detect(page)
        assert result == PageTypeEnum.INVALID


class TestDetectFromJsonLd:
    def test_detects_disease_from_jsonld(self):
        detector = PageTypeDetector()
        page = FetchedPage(
            url="https://example.com/page",
            final_url="https://example.com/page",
            title="Page",
            html="""
            <html><head><title>Page</title>
            <script type="application/ld+json">{"@type": "MedicalCondition", "name": "高血压"}</script>
            </head><body></body></html>
            """,
            status_code=200,
        )
        result = detector.detect(page)
        assert result == PageTypeEnum.DISEASE_DETAIL


class TestDetectFromHeadings:
    def test_detects_from_h1(self):
        detector = PageTypeDetector()
        page = FetchedPage(
            url="https://example.com/page",
            final_url="https://example.com/page",
            title="Page",
            html="""
            <html><head><title>Page</title></head>
            <body><h1>疾病百科 - 高血压</h1></body></html>
            """,
            status_code=200,
        )
        result = detector.detect(page)
        assert result == PageTypeEnum.DISEASE_DETAIL
