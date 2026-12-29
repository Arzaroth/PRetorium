import time
from threading import Lock

from .engine import Refused, Retry


class Budget:
    def __init__(self):
        self.lock = Lock()
        self.blocked = 0.0
        self.failures = 0
        self.windows: dict[str, tuple[float, int, int]] = {}

    def admit(self, resource, priority, writing):
        with self.lock:
            now = time.time()
            reset, remaining, floor = self.windows.get(resource, (0, 0, 0))
            if self.blocked > now or (
                reset > now and remaining <= (0 if priority else floor)
            ):
                error = Refused if writing else Retry
                raise error("GitHub budget exhausted, wait for reset")
            if reset > now:
                self.windows[resource] = reset, remaining - 1, floor

    def observe(self, resource, headers, code):
        h = {k.lower(): v for k, v in (headers or {}).items()}
        with self.lock:
            now = time.time()
            remaining = h.get("x-ratelimit-remaining")
            reset = float(h.get("x-ratelimit-reset", 0))
            if remaining is not None and reset > now:
                old, left, _ = self.windows.get(resource, (0, 0, 0))
                if reset >= old:
                    count = (
                        min(left, int(remaining)) if old == reset else int(remaining)
                    )
                    self.windows[resource] = (
                        reset,
                        count,
                        int(h.get("x-ratelimit-limit", 5000)) // 20,
                    )
            if code == 429 or (
                code == 403
                and (
                    remaining == "0"
                    or "retry-after" in h
                    or "secondary rate limit" in h
                )
            ):
                self.failures = min(6, self.failures + 1)
                delay = int(h.get("retry-after", 0)) or 60 * 2 ** (self.failures - 1)
                self.blocked = max(
                    self.blocked, now + delay, reset if remaining == "0" else 0
                )
                return True
            if code == 200 and self.blocked <= now:
                self.failures = 0
            return False
