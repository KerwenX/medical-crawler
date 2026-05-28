"""Tests for MetricsCollector — thread-safe metric tracking."""

import time

import pytest

from core.logging_.metrics import MetricsCollector


class TestMetricsCollector:
    def setup_method(self):
        self.m = MetricsCollector()

    def test_record_discovered(self):
        self.m.record_discovered(5)
        assert self.m.urls_discovered == 5
        self.m.record_discovered()
        assert self.m.urls_discovered == 6

    def test_record_fetch(self):
        self.m.record_fetch(200, content_length=1024)
        assert self.m.urls_fetched == 1
        assert self.m.status_code_counts[200] == 1
        assert self.m.bytes_downloaded == 1024

    def test_record_parse(self):
        self.m.record_parse("disease")
        self.m.record_parse("disease")
        self.m.record_parse("symptom")
        assert self.m.urls_parsed == 3
        assert self.m.entities_extracted["disease"] == 2
        assert self.m.entities_extracted["symptom"] == 1

    def test_record_failure(self):
        self.m.record_failure(500)
        self.m.record_failure(404)
        assert self.m.urls_failed == 2
        assert self.m.status_code_counts[500] == 1
        assert self.m.status_code_counts[404] == 1

    def test_record_skip(self):
        self.m.record_skip()
        assert self.m.urls_skipped == 1

    def test_record_timeout(self):
        self.m.record_timeout()
        assert self.m.urls_timed_out == 1

    def test_record_blocked(self):
        self.m.record_blocked()
        assert self.m.urls_blocked == 1

    def test_record_retry(self):
        self.m.record_retry()
        self.m.record_retry()
        assert self.m.retry_total == 2

    def test_record_parse_failure(self):
        self.m.record_parse_failure()
        assert self.m.parse_failures == 1

    def test_elapsed_seconds(self):
        assert self.m.elapsed_seconds >= 0.0
        time.sleep(0.05)
        assert self.m.elapsed_seconds > 0

    def test_fetch_rate(self):
        self.m.record_fetch(200)
        # Wait a tiny bit so rate isn't infinite
        time.sleep(0.05)
        rate = self.m.fetch_rate
        assert rate > 0

    def test_success_rate(self):
        self.m.record_fetch(200)
        self.m.record_fetch(200)
        self.m.record_parse("disease")
        self.m.record_parse("disease")
        self.m.record_failure(500)
        # 3 fetches, 2 parsed = 2/3 = ~0.67
        sr = self.m.success_rate
        assert sr == pytest.approx(2 / 3, 0.01)

    def test_should_log(self):
        assert self.m.should_log(interval=0.0)  # first call always true with zero interval
        # Second call should be false because last_log_time was just updated
        assert self.m.should_log(interval=60.0) is False

    def test_status_line_format(self):
        line = self.m.status_line("test")
        assert "test" in line
        assert "discovered=" in line
        assert "fetched=" in line

    def test_to_dict(self):
        self.m.record_discovered(10)
        self.m.record_fetch(200)
        self.m.record_parse("disease")
        d = self.m.to_dict()
        assert d["urls_discovered"] == 10
        assert d["urls_fetched"] == 1
        assert d["urls_parsed"] == 1
        assert d["entities_extracted"]["disease"] == 1
        assert "elapsed_seconds" in d
