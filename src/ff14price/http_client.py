# -*- coding: utf-8 -*-
"""传输层：超时、gzip、重试、429/5xx 退避、全局限流。不含任何端点语义。"""
import gzip
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import __version__ as _PKG_VERSION

# 对外标识：产品名/版本，版本随包号自动跟随，避免与程序版本脱节
UA = "FF14universalisPriceQuery/%s" % _PKG_VERSION


class HttpError(Exception):
    def __init__(self, kind: str, status: int = 0, detail: str = ""):
        self.kind = kind          # timeout / network / http / decode / cancelled
        self.status = status
        self.detail = detail
        super().__init__("%s%s %s" % (kind, " %d" % status if status else "", detail))


class RateLimiter:
    """令牌桶，线程安全。"""
    def __init__(self, rate: float = 10.0, burst: float = None):
        self.rate = max(0.5, float(rate))
        self.capacity = float(burst if burst is not None else max(1.0, self.rate))
        self._tokens = self.capacity
        self._ts = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self, cancel=None) -> bool:
        while True:
            with self._lock:
                now = time.monotonic()
                self._tokens = min(self.capacity, self._tokens + (now - self._ts) * self.rate)
                self._ts = now
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return True
                wait = (1.0 - self._tokens) / self.rate
            if cancel is not None and cancel():
                return False
            time.sleep(min(wait, 0.05))


def _cancelled(cancel) -> bool:
    return cancel is not None and bool(cancel())


def _sleep_cancel(sec: float, cancel=None) -> bool:
    """可分片的退避等待：期间检测取消，返回 False 表示已取消。"""
    if cancel is None:
        time.sleep(sec)
        return True
    end = time.monotonic() + sec
    while True:
        if cancel():
            return False
        left = end - time.monotonic()
        if left <= 0:
            return True
        time.sleep(min(0.05, left))


def _read_body(resp, cancel=None, chunk: int = 65536) -> bytes:
    """分块读取响应体，每块之间检测取消。

    取消要"点了就停"：阻塞的 read() 只能等 socket 超时，分块后通常几十毫秒内
    就能观察到取消标志并抛 HttpError("cancelled")。
    """
    parts = []
    while True:
        if _cancelled(cancel):
            raise HttpError("cancelled")
        b = resp.read(chunk)
        if not b:
            break
        parts.append(b)
    return b"".join(parts)


def get_json(url: str, params: dict = None, timeout: float = 20, retries: int = 3,
             limiter: RateLimiter = None, cancel=None) -> dict:
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    last = None
    for attempt in range(retries + 1):
        if _cancelled(cancel):
            raise HttpError("cancelled")
        if limiter is not None and not limiter.acquire(cancel):
            raise HttpError("cancelled")
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept": "application/json", "Accept-Encoding": "gzip"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = _read_body(resp, cancel)
                if resp.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return json.loads(body.decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            last = HttpError("http", e.code, e.reason or "")
            if e.code == 429 or 500 <= e.code < 600:
                if attempt < retries and _sleep_cancel((2 ** attempt) * 1.0, cancel):
                    continue
            raise last
        except urllib.error.URLError as e:
            last = HttpError("network", 0, str(getattr(e, "reason", e))[:160])
            if attempt < retries and _sleep_cancel((2 ** attempt) * 0.8, cancel):
                continue
            raise last
        except (TimeoutError, OSError) as e:
            last = HttpError("timeout", 0, str(e)[:160])
            if attempt < retries and _sleep_cancel((2 ** attempt) * 0.8, cancel):
                continue
            raise last
        except ValueError as e:
            raise HttpError("decode", 0, str(e)[:160])
    raise last or HttpError("network")


def get_bytes(url: str, headers: dict = None, timeout: float = 20, retries: int = 2) -> bytes:
    """抓原始字节（用于 HTML/JS 片段的实时解析）。不解析 JSON。"""
    hdr = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        hdr.update(headers)
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return body
        except urllib.error.HTTPError as e:
            last = HttpError("http", e.code, e.reason or "")
            if e.code == 206:
                raise last
            if attempt < retries:
                time.sleep(0.6 * (attempt + 1))
                continue
            raise last
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = HttpError("network", 0, str(getattr(e, "reason", e))[:160])
            if attempt < retries:
                time.sleep(0.6 * (attempt + 1))
                continue
            raise last
    raise last or HttpError("network")
