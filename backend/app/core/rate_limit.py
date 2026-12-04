"""Fixed-window rate limiting backed by Redis (atomic INCR with EXPIRE)."""

from __future__ import annotations

import time
from dataclasses import dataclass

from redis.asyncio import Redis

WINDOW_SECONDS = 60


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset_seconds: int


async def check_rate_limit(redis: Redis, scope: str, key: str, limit: int) -> RateLimitResult:
    now = time.time()
    bucket = int(now // WINDOW_SECONDS)
    redis_key = f"rl:{scope}:{key}:{bucket}"
    pipe = redis.pipeline()
    pipe.incr(redis_key)
    pipe.expire(redis_key, WINDOW_SECONDS + 1)
    count_raw, _ = await pipe.execute()
    count = int(count_raw)
    reset = WINDOW_SECONDS - int(now % WINDOW_SECONDS)
    return RateLimitResult(
        allowed=count <= limit,
        limit=limit,
        remaining=max(0, limit - count),
        reset_seconds=max(1, reset),
    )
