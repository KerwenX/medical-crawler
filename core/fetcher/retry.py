"""Retry controller with exponential backoff and jitter."""

from __future__ import annotations

import asyncio
import random
from typing import Any, Awaitable, Callable, TypeVar

from loguru import logger

T = TypeVar("T")


class MaxRetriesExceeded(Exception):
    """Raised when all retry attempts have been exhausted."""

    def __init__(self, url: str, attempts: int, last_error: str = ""):
        self.url = url
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(f"Max retries exceeded for {url} after {attempts} attempts: {last_error}")


class RetryController:
    """Exponential backoff retry with jitter."""

    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        backoff_factor: float = 2.0,
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.backoff_factor = backoff_factor

    async def execute(
        self,
        fn: Callable[..., Awaitable[T]],
        *args: Any,
        url: str = "",
        on_retry: Callable[[int, Exception], None] | None = None,
        **kwargs: Any,
    ) -> T:
        """Execute an async function with retries.

        Args:
            fn: Async callable to retry.
            *args: Positional args passed to fn.
            url: Optional URL for logging context.
            on_retry: Optional callback called with (attempt, exception).
            **kwargs: Keyword args passed to fn.

        Returns:
            The return value of fn on success.

        Raises:
            MaxRetriesExceeded: When all attempts fail.
        """
        attempts = 0
        last_error = ""

        while True:
            try:
                return await fn(*args, **kwargs)
            except Exception as exc:
                attempts += 1
                last_error = str(exc)

                if attempts > self.max_retries:
                    raise MaxRetriesExceeded(
                        url=url, attempts=attempts, last_error=last_error
                    ) from exc

                delay = self._calc_delay(attempts)
                logger.warning(
                    f"[retry] attempt={attempts}/{self.max_retries} "
                    f"url={url or 'N/A'} delay={delay:.1f}s error={exc}"
                )
                if on_retry:
                    on_retry(attempts, exc)
                await asyncio.sleep(delay)

    def _calc_delay(self, attempt: int) -> float:
        delay = self.base_delay * (self.backoff_factor ** (attempt - 1))
        delay = min(delay, self.max_delay)
        jitter = random.uniform(0, delay * 0.5)
        return delay + jitter
