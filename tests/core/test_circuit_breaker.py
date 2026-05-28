"""Tests for CircuitBreaker."""

import time

from core.fetcher.circuit_breaker import CircuitBreaker, CircuitState


class TestCircuitBreaker:
    def test_initial_state_is_closed(self):
        cb = CircuitBreaker(site_name="test")
        assert cb.state == CircuitState.CLOSED
        assert cb.allow_request() is True

    def test_opens_after_threshold_failures(self):
        cb = CircuitBreaker(site_name="test", failure_threshold=3)
        for _ in range(3):
            assert cb.allow_request() is True
            cb.record_failure()
        assert cb.state == CircuitState.OPEN
        assert cb.allow_request() is False

    def test_success_resets_failure_count(self):
        cb = CircuitBreaker(site_name="test", failure_threshold=5)
        cb.record_failure()
        cb.record_failure()
        cb.record_success()  # resets in CLOSED state
        cb.record_failure()
        cb.record_failure()
        cb.record_failure()
        cb.record_failure()
        # After reset: failures=0 before last 4 failures
        # Need 5 consecutive failures
        assert cb.state == CircuitState.CLOSED

    def test_transitions_to_half_open_after_timeout(self):
        cb = CircuitBreaker(
            site_name="test", failure_threshold=2, timeout_seconds=0.01
        )
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN
        time.sleep(0.02)
        assert cb.allow_request() is True
        assert cb.state == CircuitState.HALF_OPEN

    def test_half_open_success_closes_circuit(self):
        cb = CircuitBreaker(
            site_name="test", failure_threshold=2, timeout_seconds=0.01
        )
        cb.record_failure()
        cb.record_failure()
        time.sleep(0.02)
        assert cb.allow_request() is True
        cb.record_success()
        assert cb.state == CircuitState.CLOSED

    def test_half_open_failure_reopens_circuit(self):
        cb = CircuitBreaker(
            site_name="test", failure_threshold=2, timeout_seconds=0.01
        )
        cb.record_failure()
        cb.record_failure()
        time.sleep(0.02)
        assert cb.allow_request() is True
        cb.record_failure()
        assert cb.state == CircuitState.OPEN

    def test_half_open_limits_trial_requests(self):
        cb = CircuitBreaker(
            site_name="test",
            failure_threshold=2,
            timeout_seconds=0.01,
            half_open_max=1,  # transition + 1 half_open = 2 True, then False
        )
        cb.record_failure()
        cb.record_failure()
        time.sleep(0.05)
        assert cb.allow_request() is True  # transition request
        assert cb.allow_request() is True  # half_open request 1
        assert cb.allow_request() is False  # exceeded
