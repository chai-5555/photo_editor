"""进程内滑动窗口限流器（当前单 worker 部署使用）。"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Callable

MAX_KEYS = 10_000
MAX_KEY_IDLE_SECONDS = 3600

REGISTER_LIMIT = (5, 3600)
LOGIN_LIMIT = (30, 600)
LOGIN_FAIL_LIMIT = (5, 300)


class SlidingWindowLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = {}
        self._windows: dict[str, float] = {}

    @staticmethod
    def _prune_key(events: deque[float], now: float, window_seconds: float) -> None:
        cutoff = now - window_seconds
        while events and events[0] <= cutoff:
            events.popleft()

    def _prune_idle(self, now: float) -> None:
        stale = [
            key
            for key, events in self._events.items()
            if not events or now - events[-1] > self._windows.get(key, MAX_KEY_IDLE_SECONDS)
        ]
        for key in stale:
            del self._events[key]
            self._windows.pop(key, None)

    def _ensure_capacity(self, now: float) -> None:
        """硬上限：先清理过期 key，仍超限则淘汰最久未使用的 key。"""
        if len(self._events) < MAX_KEYS:
            return
        self._prune_idle(now)
        while len(self._events) >= MAX_KEYS:
            oldest = min(
                self._events,
                key=lambda key: self._events[key][-1] if self._events[key] else float("-inf"),
            )
            del self._events[oldest]
            self._windows.pop(oldest, None)

    def allow(self, key: str, limit: int, window_seconds: float) -> bool:
        now = self._clock()
        with self._lock:
            events = self._events.get(key)
            if events is None:
                self._ensure_capacity(now)
                events = deque()
                self._events[key] = events
            self._windows[key] = window_seconds
            self._prune_key(events, now, window_seconds)
            if len(events) >= limit:
                return False
            events.append(now)
            return True

    def would_allow(self, key: str, limit: int, window_seconds: float) -> bool:
        now = self._clock()
        with self._lock:
            events = self._events.get(key)
            if events is None:
                return True
            self._windows[key] = window_seconds
            self._prune_key(events, now, window_seconds)
            return len(events) < limit

    def record(self, key: str, window_seconds: float) -> None:
        now = self._clock()
        with self._lock:
            if key not in self._events:
                self._ensure_capacity(now)
            events = self._events.setdefault(key, deque())
            self._windows[key] = window_seconds
            self._prune_key(events, now, window_seconds)
            events.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)
            self._windows.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()
            self._windows.clear()


limiter = SlidingWindowLimiter()
