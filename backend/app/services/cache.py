"""Tiny in-process TTL cache for external API responses."""
import time
from typing import Any

_store: dict[str, tuple[float, Any]] = {}


def get(key: str) -> Any | None:
    item = _store.get(key)
    if not item:
        return None
    expires, value = item
    if expires < time.monotonic():
        _store.pop(key, None)
        return None
    return value


def set(key: str, value: Any, ttl: float) -> None:  # noqa: A001
    if len(_store) > 2000:
        _store.clear()
    _store[key] = (time.monotonic() + ttl, value)


def clear() -> None:
    _store.clear()
