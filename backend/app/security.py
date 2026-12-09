from __future__ import annotations

import threading
import time
from collections import deque
from fastapi import Request


class SlidingWindowRateLimiter:
    """In-memory per-IP sliding-window rate limiter with bounded key storage."""

    def __init__(
        self,
        max_requests: int = 30,
        window_seconds: int = 60,
        max_tracked_keys: int = 10_000,
    ) -> None:
        self.max_requests = max(1, max_requests)
        self.window_seconds = max(1, window_seconds)
        self.max_tracked_keys = max(100, max_tracked_keys)
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _evict_expired(self, now: float) -> None:
        cutoff = now - self.window_seconds
        expired_keys = [
            key for key, timestamps in self._hits.items() if not timestamps or timestamps[-1] <= cutoff
        ]
        for key in expired_keys:
            del self._hits[key]

    def check(self, key: str) -> tuple[bool, int]:
        """Return `(allowed, retry_after_seconds)` for the given client key."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            if len(self._hits) >= self.max_tracked_keys and key not in self._hits:
                self._evict_expired(now)
                if len(self._hits) >= self.max_tracked_keys:
                    # Drop the oldest tracked bucket to keep memory strictly bounded
                    oldest_key = next(iter(self._hits))
                    del self._hits[oldest_key]

            bucket = self._hits.get(key)
            if bucket is None:
                bucket = deque()
                self._hits[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, retry_after

            bucket.append(now)
            return True, 0


def get_client_ip(request: Request, trust_proxy_headers: bool = False) -> str:
    """Extract client IP, only honoring forwarded headers when behind a trusted proxy."""
    if trust_proxy_headers:
        cf_ip = request.headers.get("cf-connecting-ip", "").strip()
        if cf_ip:
            return cf_ip
        forwarded_for = request.headers.get("x-forwarded-for", "").strip()
        if forwarded_for:
            first_hop = forwarded_for.split(",")[0].strip()
            if first_hop:
                return first_hop
    if request.client and request.client.host:
        return request.client.host
    return "unknown"
