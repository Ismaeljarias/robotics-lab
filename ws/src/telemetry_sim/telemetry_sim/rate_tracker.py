"""ROS-free stream statistics, so the logic is unit-testable without a graph."""
from collections import deque
from dataclasses import dataclass
from typing import Optional

OK, WARN, STALE = 'ok', 'warn', 'stale'


@dataclass(frozen=True)
class StreamStatus:
    level: str
    rate_hz: float
    age_s: Optional[float]
    latency_ms: Optional[float]
    message: str


class RateTracker:
    """Tracks receive times of one stream over a sliding window.

    Times are seconds from the node clock, injected by the caller, so the
    tracker works the same with wall time and with /clock in simulation.
    """

    def __init__(self, expected_hz: float, window_s: float = 2.0,
                 stale_after_s: float = 0.5, min_rate_ratio: float = 0.8):
        if expected_hz <= 0 or window_s <= 0 or stale_after_s <= 0:
            raise ValueError('expected_hz, window_s and stale_after_s must be > 0')
        self.expected_hz = expected_hz
        self.window_s = window_s
        self.stale_after_s = stale_after_s
        self.min_rate_ratio = min_rate_ratio
        self._stamps: deque = deque()
        self._last_latency_s: Optional[float] = None

    def record(self, now_s: float, sent_s: Optional[float] = None) -> None:
        self._stamps.append(now_s)
        if sent_s is not None:
            self._last_latency_s = now_s - sent_s
        self._trim(now_s)

    def _trim(self, now_s: float) -> None:
        cutoff = now_s - self.window_s
        while self._stamps and self._stamps[0] < cutoff:
            self._stamps.popleft()

    def rate_hz(self, now_s: float) -> float:
        self._trim(now_s)
        n = len(self._stamps)
        if n < 2:
            return 0.0
        span = self._stamps[-1] - self._stamps[0]
        return (n - 1) / span if span > 0 else 0.0

    def status(self, now_s: float) -> StreamStatus:
        last = self._stamps[-1] if self._stamps else None
        age = None if last is None else now_s - last
        rate = self.rate_hz(now_s)
        latency_ms = None if self._last_latency_s is None else self._last_latency_s * 1000.0

        if age is None:
            return StreamStatus(STALE, 0.0, None, latency_ms, 'no messages yet')
        if age > self.stale_after_s:
            return StreamStatus(STALE, rate, age, latency_ms, f'no message for {age:.2f}s')
        if rate < self.expected_hz * self.min_rate_ratio:
            return StreamStatus(WARN, rate, age, latency_ms,
                                f'rate {rate:.1f}Hz below {self.expected_hz * self.min_rate_ratio:.1f}Hz')
        return StreamStatus(OK, rate, age, latency_ms, 'ok')
