from __future__ import annotations

import time
from collections import defaultdict, deque

from app.core.errors import AppError


class LoginRateLimiter:
    """Single-process login limiter.

    The final administrator login security policy is still PENDING (P06).
    Values are configurable and this implementation is not a substitute for
    the final policy.
    """

    def __init__(self, attempts: int, window_seconds: int) -> None:
        self.attempts = attempts
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> None:
        events = self._events[key]
        while events and now - events[0] >= self.window_seconds:
            events.popleft()

    def check(self, key: str) -> None:
        now = time.monotonic()
        self._prune(key, now)
        if len(self._events[key]) >= self.attempts:
            raise AppError(
                "RATE_LIMITED",
                "登录尝试过于频繁，请稍后再试",
                status_code=429,
            )

    def record_failure(self, key: str) -> None:
        self._events[key].append(time.monotonic())

    def record_event(self, key: str) -> None:
        self._events[key].append(time.monotonic())

    def reset(self, key: str) -> None:
        self._events.pop(key, None)

    def clear(self) -> None:
        self._events.clear()


_limiter: LoginRateLimiter | None = None
_enrollment_limiter: LoginRateLimiter | None = None


def get_login_limiter(attempts: int, window_seconds: int) -> LoginRateLimiter:
    global _limiter
    if _limiter is None or _limiter.attempts != attempts or _limiter.window_seconds != window_seconds:
        _limiter = LoginRateLimiter(attempts, window_seconds)
    return _limiter


def get_enrollment_limiter(attempts: int, window_seconds: int) -> LoginRateLimiter:
    global _enrollment_limiter
    if (
        _enrollment_limiter is None
        or _enrollment_limiter.attempts != attempts
        or _enrollment_limiter.window_seconds != window_seconds
    ):
        _enrollment_limiter = LoginRateLimiter(attempts, window_seconds)
    return _enrollment_limiter
