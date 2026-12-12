"""Per-platform rate limiters and SQLite-backed discovery response cache."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any


class TokenBucketRateLimiter:
    """Thread-safe token bucket rate limiter per platform."""

    def __init__(self, rate_per_minute: float, burst: int = 1) -> None:
        self.rate_per_sec = max(rate_per_minute / 60.0, 0.001)
        self.capacity = max(float(burst), 1.0)
        self.tokens = self.capacity
        self.updated_at = time.monotonic()
        self._lock = threading.Lock()

    def allow(self) -> bool:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self.updated_at
            self.tokens = min(self.capacity, self.tokens + elapsed * self.rate_per_sec)
            self.updated_at = now
            if self.tokens >= 1.0:
                self.tokens -= 1.0
                return True
            return False

    def wait_time(self) -> float:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self.updated_at
            tokens = min(self.capacity, self.tokens + elapsed * self.rate_per_sec)
            if tokens >= 1.0:
                return 0.0
            return (1.0 - tokens) / self.rate_per_sec


# Conservative defaults to respect YouTube daily quotas and IG/TikTok anti-scraping limits.
PLATFORM_LIMITERS: dict[str, TokenBucketRateLimiter] = {
    "youtube": TokenBucketRateLimiter(rate_per_minute=20.0, burst=5),
    "tiktok": TokenBucketRateLimiter(rate_per_minute=4.0, burst=2),
    "instagram": TokenBucketRateLimiter(rate_per_minute=2.0, burst=1),
}


def make_cache_key(platform: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps({"platform": platform, **payload}, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def cache_get(conn: sqlite3.Connection, cache_key: str) -> Any | None:
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    row = conn.execute(
        "SELECT payload_json, expires_at FROM discovery_cache WHERE cache_key = ?",
        (cache_key,),
    ).fetchone()
    if not row:
        return None
    if row["expires_at"] < now_iso:
        conn.execute("DELETE FROM discovery_cache WHERE cache_key = ?", (cache_key,))
        return None
    return json.loads(row["payload_json"])


def cache_set(
    conn: sqlite3.Connection,
    cache_key: str,
    platform: str,
    payload: Any,
    ttl_hours: int = 24,
) -> None:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    expires = now + timedelta(hours=ttl_hours)
    conn.execute(
        """
        INSERT OR REPLACE INTO discovery_cache (cache_key, platform, payload_json, created_at, expires_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            cache_key,
            platform,
            json.dumps(payload),
            now.isoformat(),
            expires.isoformat(),
        ),
    )
