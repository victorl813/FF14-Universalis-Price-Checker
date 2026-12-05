# -*- coding: utf-8 -*-
"""会话内 TTL 缓存，进程结束即失效。"""
import threading
import time


class TtlCache:
    def __init__(self, default_ttl: float = 30.0, max_items: int = 512):
        self.default_ttl = default_ttl
        self.max_items = max_items
        self._d = {}
        self._lock = threading.Lock()

    def get(self, key):
        with self._lock:
            v = self._d.get(key)
            if not v:
                return None
            exp, val = v
            if exp < time.monotonic():
                self._d.pop(key, None)
                return None
            return val

    def put(self, key, val, ttl: float = None):
        ttl = self.default_ttl if ttl is None else ttl
        with self._lock:
            if len(self._d) >= self.max_items:
                now = time.monotonic()
                self._d = {k: v for k, v in self._d.items() if v[0] > now}
                if len(self._d) >= self.max_items:
                    self._d.clear()
            self._d[key] = (time.monotonic() + ttl, val)

    def clear(self):
        with self._lock:
            self._d.clear()
