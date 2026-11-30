"""Simple in-memory sliding-window rate limiter (per process)."""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status

_hits: dict[str, deque] = defaultdict(deque)


def check(key: str, limit: int, window_seconds: int = 60) -> None:
    now = time.monotonic()
    q = _hits[key]
    while q and q[0] <= now - window_seconds:
        q.popleft()
    if len(q) >= limit:
        retry = int(window_seconds - (now - q[0])) + 1
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Too many requests. Please wait {retry}s and try again.",
                            headers={"Retry-After": str(retry)})
    q.append(now)


def reset() -> None:
    _hits.clear()
