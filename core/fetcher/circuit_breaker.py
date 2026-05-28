"""Circuit breaker pattern — prevents cascading failures.

State machine: CLOSED -> OPEN -> HALF_OPEN -> CLOSED (or OPEN).
- CLOSED: normal operation, requests allowed
- OPEN: failures exceeded threshold, requests blocked
- HALF_OPEN: trial period, limited requests allowed to test recovery

Adapted for per-site deployment: if a site goes down or starts rate-limiting
aggressively, the circuit opens to stop wasting requests.
"""

from __future__ import annotations

import time
import threading
from enum import Enum
from dataclasses import dataclass, field

from loguru import logger


class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreaker:
    failure_threshold: int = 5
    timeout_seconds: float = 60.0
    half_open_max: int = 3
    site_name: str = ""

    _state: CircuitState = CircuitState.CLOSED
    _failure_count: int = 0
    _opened_at: float = 0.0
    _half_open_requests: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def allow_request(self) -> bool:
        """Check if a request should be allowed."""
        with self._lock:
            if self._state == CircuitState.CLOSED:
                return True
            if self._state == CircuitState.OPEN:
                if time.monotonic() - self._opened_at >= self.timeout_seconds:
                    self._transition_to(CircuitState.HALF_OPEN)
                    self._half_open_requests = 0
                    return True
                return False
            if self._state == CircuitState.HALF_OPEN:
                if self._half_open_requests < self.half_open_max:
                    self._half_open_requests += 1
                    return True
                return False
            return False

    def record_success(self) -> None:
        """Called when a request succeeds."""
        with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                # Reset — site is back
                self._transition_to(CircuitState.CLOSED)
            elif self._state == CircuitState.CLOSED:
                self._failure_count = 0

    def record_failure(self) -> None:
        """Called when a request fails."""
        with self._lock:
            self._failure_count += 1
            if (
                self._state == CircuitState.CLOSED
                and self._failure_count >= self.failure_threshold
            ):
                self._transition_to(CircuitState.OPEN)
            elif self._state == CircuitState.HALF_OPEN:
                self._transition_to(CircuitState.OPEN)

    @property
    def state(self) -> CircuitState:
        with self._lock:
            return self._state

    def _transition_to(self, new_state: CircuitState) -> None:
        old = self._state
        self._state = new_state
        if new_state == CircuitState.OPEN:
            self._opened_at = time.monotonic()
        elif new_state == CircuitState.CLOSED:
            self._failure_count = 0
            self._half_open_requests = 0
        logger.info(
            f"[circuit] {self.site_name} {old.value} -> {new_state.value}"
        )
