import logging
import threading
import time
from collections import defaultdict, deque


class SimpleRateLimiter:
    def __init__(self, limit: int = 60, window_seconds: int = 60) -> None:
        self.limit = max(1, limit)
        self.window_seconds = max(1, window_seconds)
        self._history: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._logger = logging.getLogger(__name__)

    def is_allowed(self, key: str) -> tuple[bool, int]:
        now = time.time()
        cutoff = now - self.window_seconds

        with self._lock:
            history = self._history[key]
            while history and history[0] < cutoff:
                history.popleft()

            if len(history) >= self.limit:
                retry_after = max(1, int(self.window_seconds - (now - history[0])))
                allowed = False
            else:
                history.append(now)
                allowed = True
                retry_after = 0

        if not allowed:
            self._logger.warning(
                "Rate limit exceeded for key=%s limit=%s window_seconds=%s retry_after=%s",
                key,
                self.limit,
                self.window_seconds,
                retry_after,
            )

        return allowed, retry_after
