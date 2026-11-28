"""In-process rate limiters with injectable clocks (so they are testable).

Two algorithms:
  * TokenBucket   - allows short bursts, refills at a steady rate.
  * SlidingWindow - strict "N requests per window", no burst credit.

Both are thread-safe and keyed per client. In-memory state means each process
limits independently; for a multi-worker deployment put the counters in Redis
and keep the same interface.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    allowed: bool
    remaining: int
    retry_after: float  # seconds until the next request would be allowed


class TokenBucket:
    def __init__(self, rate: float, capacity: int, clock=time.monotonic):
        if rate <= 0 or capacity < 1:
            raise ValueError("rate must be > 0 and capacity >= 1")
        self.rate = float(rate)
        self.capacity = int(capacity)
        self._clock = clock
        self._lock = threading.Lock()
        self._state: dict[str, tuple[float, float]] = {}  # key -> (tokens, last_ts)

    def _refill(self, key: str, now: float) -> float:
        tokens, last = self._state.get(key, (float(self.capacity), now))
        tokens = min(self.capacity, tokens + (now - last) * self.rate)
        self._state[key] = (tokens, now)
        return tokens

    def allow(self, key: str = "default", cost: int = 1) -> Decision:
        with self._lock:
            now = self._clock()
            tokens = self._refill(key, now)
            if tokens >= cost:
                self._state[key] = (tokens - cost, now)
                return Decision(True, int(tokens - cost), 0.0)
            wait = (cost - tokens) / self.rate
            return Decision(False, 0, round(wait, 3))


class SlidingWindow:
    def __init__(self, limit: int, window_seconds: float, clock=time.monotonic):
        if limit < 1 or window_seconds <= 0:
            raise ValueError("limit >= 1 and window_seconds > 0")
        self.limit = int(limit)
        self.window = float(window_seconds)
        self._clock = clock
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str = "default") -> Decision:
        with self._lock:
            now = self._clock()
            q = self._hits.setdefault(key, deque())
            cutoff = now - self.window
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) < self.limit:
                q.append(now)
                return Decision(True, self.limit - len(q), 0.0)
            retry = q[0] + self.window - now
            return Decision(False, 0, round(max(retry, 0.0), 3))

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)
