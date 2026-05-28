"""Tests for TokenBucketRateLimiter."""

import asyncio
import time

import pytest

from core.fetcher.rate_limiter import TokenBucketRateLimiter


class TestRateLimiter:
    @pytest.mark.asyncio
    async def test_acquire_immediately_when_tokens_available(self):
        rl = TokenBucketRateLimiter(site_name="test", rate=10.0, burst=5)
        start = time.monotonic()
        for _ in range(3):
            await rl.acquire()
        elapsed = time.monotonic() - start
        # With burst=5 and rate=10, 3 acquires should be near-instant
        assert elapsed < 0.5

    @pytest.mark.asyncio
    async def test_rate_limits_when_tokens_exhausted(self):
        rl = TokenBucketRateLimiter(site_name="test", rate=2.0, burst=1)
        start = time.monotonic()
        await rl.acquire()  # burst token
        await rl.acquire()  # must wait ~0.5s
        elapsed = time.monotonic() - start
        assert elapsed >= 0.3

    @pytest.mark.asyncio
    async def test_token_refill_over_time(self):
        rl = TokenBucketRateLimiter(site_name="test", rate=10.0, burst=1)
        await rl.acquire()  # consume only token
        await asyncio.sleep(0.2)
        # After 0.2s at 10 tokens/s, should have >= 1 token
        assert rl.available_tokens >= 0.5

    @pytest.mark.asyncio
    async def test_rate_zero_point_five(self):
        rl = TokenBucketRateLimiter(site_name="test", rate=0.5, burst=1)
        start = time.monotonic()
        await rl.acquire()  # first is free (burst)
        await rl.acquire()  # must wait ~2s
        elapsed = time.monotonic() - start
        assert elapsed >= 1.0
