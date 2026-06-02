"""In-memory TTL cache for Ollie and vector store results."""

from __future__ import annotations

import hashlib
import time
from typing import Any, Generic, TypeVar

from app.config import get_settings

T = TypeVar("T")


class TTLCache(Generic[T]):
    def __init__(self, ttl_seconds: int | None = None) -> None:
        settings = get_settings()
        self.ttl = ttl_seconds if ttl_seconds is not None else settings.cache_ttl_seconds
        self._store: dict[str, tuple[float, T]] = {}

    def _key(self, namespace: str, query: str) -> str:
        digest = hashlib.sha256(f"{namespace}:{query}".encode()).hexdigest()
        return digest

    def get(self, namespace: str, query: str) -> T | None:
        key = self._key(namespace, query)
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            del self._store[key]
            return None
        return value

    def set(self, namespace: str, query: str, value: T) -> None:
        key = self._key(namespace, query)
        self._store[key] = (time.monotonic() + self.ttl, value)

    def clear(self) -> None:
        self._store.clear()


ollie_cache: TTLCache[Any] = TTLCache()
vectorstore_cache: TTLCache[Any] = TTLCache()
