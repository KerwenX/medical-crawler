"""Priority-ordered URL queue for crawl scheduling.

URLs are ordered by (priority asc, added_at asc) so that P0 (disease detail, etc.)
pages are fetched before lower-priority index/list/unknown pages.
"""

from __future__ import annotations

import heapq
import threading
from collections import deque
from typing import Optional

from schemas.common import UrlItem


class UrlQueue:
    """Thread-safe priority queue for UrlItems.

    Uses min-heap ordering: lower priority = higher urgency.
    """

    def __init__(self):
        self._heap: list[UrlItem] = []
        self._lock = threading.Lock()

    def push(self, item: UrlItem) -> None:
        """Push a single item onto the queue."""
        with self._lock:
            heapq.heappush(self._heap, item)

    def push_batch(self, items: list[UrlItem]) -> None:
        """Push multiple items at once."""
        with self._lock:
            for item in items:
                heapq.heappush(self._heap, item)

    def pop(self) -> UrlItem | None:
        """Pop the highest-priority item, or None if empty."""
        with self._lock:
            if not self._heap:
                return None
            return heapq.heappop(self._heap)

    def is_empty(self) -> bool:
        with self._lock:
            return len(self._heap) == 0

    def size(self) -> int:
        with self._lock:
            return len(self._heap)

    def drain_all(self) -> list[UrlItem]:
        """Remove and return all remaining items (for checkpoint serialization)."""
        with self._lock:
            items = []
            while self._heap:
                items.append(heapq.heappop(self._heap))
            return items

    def restore_batch(self, items: list[UrlItem]) -> None:
        """Restore items from a previous checkpoint."""
        with self._lock:
            for item in items:
                heapq.heappush(self._heap, item)
