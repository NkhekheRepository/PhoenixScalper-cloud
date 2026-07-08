import logging
import time
from datetime import datetime, timedelta
from typing import Optional, Callable
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


class BreakerState:
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


@dataclass
class BreakerStatus:
    state: str = BreakerState.CLOSED
    failure_count: int = 0
    last_failure_time: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    half_open_attempts: int = 0
    recovery_attempts: int = 0


class CircuitBreaker:
    def __init__(self, name: str, failure_threshold: int = 3, cooldown_seconds: int = 300,
                 recovery_test_count: int = 2, on_state_change: Optional[Callable] = None):
        self.name = name
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.recovery_test_count = recovery_test_count
        self.on_state_change = on_state_change
        self._state = BreakerState.CLOSED
        self._failure_count = 0
        self._last_failure_time: Optional[datetime] = None
        self._opened_at: Optional[datetime] = None
        self._half_open_attempts = 0
        self._recovery_attempts = 0
        self._success_streak = 0

    @property
    def state(self) -> str:
        if self._state == BreakerState.OPEN:
            if self._opened_at and (datetime.now() - self._opened_at).total_seconds() >= self.cooldown_seconds:
                self._transition_to(BreakerState.HALF_OPEN)
        return self._state

    def call(self, fn: Callable, *args, **kwargs):
        current = self.state
        if current == BreakerState.OPEN:
            raise Exception(f"Circuit breaker {self.name} is OPEN")
        try:
            result = fn(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise

    def _on_success(self):
        if self._state == BreakerState.HALF_OPEN:
            self._half_open_attempts += 1
            self._success_streak += 1
            if self._half_open_attempts >= self.recovery_test_count and self._success_streak >= self.recovery_test_count:
                self._transition_to(BreakerState.CLOSED)
        elif self._state == BreakerState.CLOSED:
            self._success_streak += 1
            self._failure_count = max(0, self._failure_count - 1)

    def _on_failure(self):
        self._last_failure_time = datetime.now()
        self._success_streak = 0
        if self._state == BreakerState.HALF_OPEN:
            self._transition_to(BreakerState.OPEN)
            self._opened_at = datetime.now()
        elif self._state == BreakerState.CLOSED:
            self._failure_count += 1
            if self._failure_count >= self.failure_threshold:
                self._transition_to(BreakerState.OPEN)
                self._opened_at = datetime.now()

    def _transition_to(self, new_state: str):
        old = self._state
        self._state = new_state
        logger.info(f"Circuit breaker {self.name}: {old} -> {new_state}")
        if new_state == BreakerState.OPEN:
            self._recovery_attempts += 1
            self._half_open_attempts = 0
        if new_state == BreakerState.CLOSED:
            self._failure_count = 0
            self._half_open_attempts = 0
        if self.on_state_change:
            try:
                self.on_state_change(self.name, old, new_state)
            except Exception as e:
                logger.warning(f"State change callback failed: {e}")

    def get_status(self) -> BreakerStatus:
        return BreakerStatus(
            state=self.state,
            failure_count=self._failure_count,
            last_failure_time=self._last_failure_time,
            opened_at=self._opened_at,
            half_open_attempts=self._half_open_attempts,
            recovery_attempts=self._recovery_attempts,
        )

    def reset(self):
        old = self._state
        self._state = BreakerState.CLOSED
        self._failure_count = 0
        self._last_failure_time = None
        self._opened_at = None
        self._half_open_attempts = 0
        self._recovery_attempts = 0
        self._success_streak = 0
        logger.info(f"Circuit breaker {self.name}: manually reset")
        if self.on_state_change:
            try:
                self.on_state_change(self.name, old, BreakerState.CLOSED)
            except Exception:
                pass
