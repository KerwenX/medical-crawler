"""Token bucket rate limiter for per-site request throttling.

Uses asyncio primitives for cooperative rate limiting.
"""

from __future__ import annotations

import asyncio
import time


class TokenBucketRateLimiter:
    """Async token bucket for rate-limiting outgoing requests.

    Tokens are refilled at a constant rate. Each request consumes one token.
    If no token is available, the caller sleeps until one arrives.
    """

    def __init__(self, site_name: str, rate: float = 1.0, burst: int | None = None):
        """
        Args:
            site_name: Identifier for logging.
            rate: Maximum requests per second (float, e.g., 0.5 = 1 req/2s).
            burst: Maximum burst size (default: max(1, int(rate))).
        """
        self.site_name = site_name
        self.rate = float(rate)
        self.burst = burst if burst is not None else max(1, int(rate))
        self._tokens = float(self.burst)
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Wait until a token is available and consume it."""
        async with self._lock:
            self._refill()
            if self._tokens >= 1.0:
                self._tokens -= 1.0
                return
            # Calculate wait time for next token
            wait = (1.0 - self._tokens) / self.rate
            self._tokens = 0.0
        await asyncio.sleep(wait)
        async with self._lock:
            self._refill()
            self._tokens -= 1.0

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(float(self.burst), self._tokens + elapsed * self.rate)
        self._last_refill = now

    @property
    def available_tokens(self) -> float:
        """Current token count (best-effort, not locked)."""
        now = time.monotonic()
        elapsed = now - self._last_refill
        return min(float(self.burst), self._tokens + elapsed * self.rate)
