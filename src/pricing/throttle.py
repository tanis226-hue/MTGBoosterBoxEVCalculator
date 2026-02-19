"""
Simple rate-limiter that enforces a minimum interval between calls.

Default: 10 requests / minute  (free-tier JustTCG limit).
"""

import time


class Throttle:
    """Block the caller until enough time has elapsed since the last call."""

    def __init__(self, per_minute: int = 10) -> None:
        self.min_interval: float = 60.0 / float(per_minute)
        self._last: float = 0.0

    def wait(self) -> None:
        """Sleep if needed to respect the rate limit."""
        now = time.time()
        elapsed = now - self._last
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last = time.time()
