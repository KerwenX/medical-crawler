"""Tests for UrlQueue — priority-ordered URL queue."""

import pytest
from schemas.common import UrlItem, PageTypeEnum
from core.queue.url_queue import UrlQueue


class TestPushPop:
    def test_pop_returns_none_when_empty(self):
        q = UrlQueue()
        assert q.pop() is None

    def test_push_single_pop_single(self):
        q = UrlQueue()
        item = UrlItem(url="https://example.com/disease/1", page_type=PageTypeEnum.DISEASE_DETAIL, priority=0)
        q.push(item)
        result = q.pop()
        assert result is not None
        assert result.url == "https://example.com/disease/1"

    def test_p0_before_p1(self):
        q = UrlQueue()
        p1 = UrlItem(url="https://example.com/list", page_type=PageTypeEnum.LIST, priority=1)
        p0 = UrlItem(url="https://example.com/disease/1", page_type=PageTypeEnum.DISEASE_DETAIL, priority=0)
        q.push(p1)
        q.push(p0)
        first = q.pop()
        assert first.url == "https://example.com/disease/1"

    def test_same_priority_fifo_by_time(self):
        q = UrlQueue()
        a = UrlItem(url="https://example.com/a", priority=0, added_at=1.0)
        b = UrlItem(url="https://example.com/b", priority=0, added_at=2.0)
        q.push(a)
        q.push(b)
        assert q.pop().url == "https://example.com/a"
        assert q.pop().url == "https://example.com/b"

    def test_disease_priority_order(self, sample_url_items):
        q = UrlQueue()
        for item in sample_url_items:
            q.push(item)
        # Disease detail (P0) should come out before list (P1), search (P4), invalid (P9)
        urls_in_order = []
        while not q.is_empty():
            urls_in_order.append(q.pop().url)
        assert urls_in_order.index("https://example.com/disease/1") < urls_in_order.index("https://example.com/list")
        assert urls_in_order.index("https://example.com/disease/1") < urls_in_order.index("https://example.com/invalid")

    def test_size(self):
        q = UrlQueue()
        assert q.size() == 0
        q.push(UrlItem(url="https://example.com/a", priority=0))
        assert q.size() == 1
        q.pop()
        assert q.size() == 0

    def test_is_empty(self):
        q = UrlQueue()
        assert q.is_empty()
        q.push(UrlItem(url="https://example.com/a", priority=0))
        assert not q.is_empty()


class TestBatch:
    def test_push_batch(self):
        q = UrlQueue()
        items = [
            UrlItem(url="https://example.com/a", priority=1),
            UrlItem(url="https://example.com/b", priority=0),
            UrlItem(url="https://example.com/c", priority=2),
        ]
        q.push_batch(items)
        assert q.size() == 3
        assert q.pop().url == "https://example.com/b"


class TestCheckpoint:
    def test_drain_all(self):
        q = UrlQueue()
        items = [
            UrlItem(url="https://example.com/a", priority=1),
            UrlItem(url="https://example.com/b", priority=0),
        ]
        q.push_batch(items)
        drained = q.drain_all()
        assert len(drained) == 2
        assert q.is_empty()

    def test_restore_batch(self):
        q = UrlQueue()
        items = [
            UrlItem(url="https://example.com/a", priority=1),
            UrlItem(url="https://example.com/b", priority=0),
        ]
        q.restore_batch(items)
        assert q.size() == 2
        assert q.pop().url == "https://example.com/b"
