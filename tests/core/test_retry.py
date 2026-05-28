"""Tests for RetryController."""

import asyncio
import time

import pytest

from core.fetcher.retry import RetryController, MaxRetriesExceeded


class TestRetryController:
    @pytest.mark.asyncio
    async def test_success_on_first_attempt(self):
        rc = RetryController(max_retries=2)
        call_count = 0

        async def succeed():
            nonlocal call_count
            call_count += 1
            return "ok"

        result = await rc.execute(succeed)
        assert result == "ok"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_success_on_retry(self):
        rc = RetryController(max_retries=3, base_delay=0.01)
        call_count = 0

        async def fail_then_succeed():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("fail")
            return "ok"

        start = time.monotonic()
        result = await rc.execute(fail_then_succeed)
        elapsed = time.monotonic() - start
        assert result == "ok"
        assert call_count == 3
        # Backoff with base 0.01: attempt 1: 0.01+0.005, attempt 2: 0.02+0.01
        # Total delay should be small
        assert elapsed < 0.5

    @pytest.mark.asyncio
    async def test_exceeds_max_retries(self):
        rc = RetryController(max_retries=2, base_delay=0.001)

        async def always_fail():
            raise RuntimeError("broken")

        with pytest.raises(MaxRetriesExceeded) as exc:
            await rc.execute(always_fail, url="https://example.com/fail")
        assert exc.value.url == "https://example.com/fail"
        assert exc.value.attempts == 3  # 2 retries + 1 initial = 3 attempts

    @pytest.mark.asyncio
    async def test_on_retry_callback(self):
        retry_attempts = []
        rc = RetryController(max_retries=2, base_delay=0.001)

        def on_retry(attempt, exc):
            retry_attempts.append(attempt)

        async def fail_twice_then_ok():
            if len(retry_attempts) < 2:
                raise ValueError("fail")
            return "ok"

        result = await rc.execute(fail_twice_then_ok, on_retry=on_retry)
        assert result == "ok"
        assert retry_attempts == [1, 2]
