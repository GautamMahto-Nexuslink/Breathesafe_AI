"""Per-key asyncio locks to serialise generate-once operations (e.g. concurrent first loads)."""
import asyncio
from collections import defaultdict

_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


def lock_for(key: str) -> asyncio.Lock:
    if len(_locks) > 5000:
        for k in [k for k, v in _locks.items() if not v.locked()]:
            _locks.pop(k, None)
    return _locks[key]
