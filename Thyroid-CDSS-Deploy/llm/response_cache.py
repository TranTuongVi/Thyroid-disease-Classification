"""Bộ nhớ đệm phản hồi LLM (ResponseCache) với khóa băm SHA-256 và TTL."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from typing import Any, Mapping, Optional


class ResponseCache:
    """LRU + TTL cache cho kết quả diễn giải LLM, tiết kiệm quota Free Tier."""

    def __init__(self, max_size: int = 500, ttl_seconds: int = 1800) -> None:
        if max_size <= 0 or ttl_seconds <= 0:
            raise ValueError("max_size và ttl_seconds phải > 0.")
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    @staticmethod
    def compute_key(
        features: Mapping[str, Any],
        model: str,
        prompt_template_hash: str,
        rag_hash: str,
        validator_version: str = "v1",
        user_question: Optional[str] = None,
    ) -> str:
        """Tính khóa băm SHA256(features + model + prompt_template_hash + rag_hash + validator_version)."""
        normalized_features = {
            str(k): (None if v is None else v)
            for k, v in sorted(features.items(), key=lambda kv: str(kv[0]))
        }
        payload = {
            "features": normalized_features,
            "model": model,
            "prompt_template_hash": prompt_template_hash,
            "rag_hash": rag_hash,
            "validator_version": validator_version,
            "user_question": user_question or "",
        }
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Optional[Any]:
        now = time.monotonic()
        with self._lock:
            item = self._store.get(key)
            if item is None:
                self._misses += 1
                return None
            ts, val = item
            if now - ts > self.ttl_seconds:
                del self._store[key]
                self._misses += 1
                return None
            self._store.move_to_end(key)
            self._hits += 1
            return val

    def set(self, key: str, value: Any) -> None:
        now = time.monotonic()
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (now, value)
            while len(self._store) > self.max_size:
                self._store.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
            self._hits = 0
            self._misses = 0

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "size": len(self._store),
                "max_size": self.max_size,
                "ttl_seconds": self.ttl_seconds,
                "hits": self._hits,
                "misses": self._misses,
            }
