# -*- coding: utf-8 -*-
"""抓取站点语言列表（实时），失败回落内置 data/langs.json。只依赖 http_client。"""
import codecs
import json
import os
import re

from . import http_client, paths

HOME = "https://universalis.app/"
CHUNK_RE = re.compile(r"(/_next/static/chunks/pages/_app-[0-9a-f]+\.js)")
OPT_RE = re.compile(r'option",\{value:"([a-z]{2,3})",children:"(.*?)"')
TAIL_BYTES = 262144

_state = {"source": "none", "langs": [], "error": ""}


def _unescape(s: str) -> str:
    try:
        return codecs.decode(s.encode("latin-1", "backslashreplace"), "unicode_escape")
    except (UnicodeDecodeError, ValueError):
        return s


def load_fallback() -> list:
    p = os.path.join(paths.data_dir(), "langs.json")
    try:
        with open(p, "r", encoding="utf-8") as f:
            return list(json.load(f).get("langs") or [])
    except (OSError, ValueError):
        return []


def fetch_langs(timeout: float = 8.0) -> list:
    """返回 [{"value","label"}]；失败抛异常，由调用方回落。"""
    html = http_client.get_bytes(HOME, timeout=timeout, retries=2).decode("utf-8", "replace")
    m = CHUNK_RE.search(html)
    if not m:
        raise ValueError("chunk path not found")
    chunk = HOME.rstrip("/") + m.group(1)
    body = http_client.get_bytes(chunk, headers={"Range": "bytes=-%d" % TAIL_BYTES,
                                                "Accept-Encoding": "identity"},
                                 timeout=timeout, retries=2)
    text = body.decode("utf-8", "replace")
    i = text.find('id:"languages"')
    if i < 0:
        raise ValueError("languages anchor not found")
    j = text.find('id:"timezones"', i)
    seg = text[i:j if j > i else i + 4000]
    out = []
    for value, label in OPT_RE.findall(seg):
        item = {"value": value, "label": _unescape(label)}
        if item not in out:
            out.append(item)
    if not out:
        raise ValueError("no options parsed")
    return out


def sync(timeout: float = 8.0) -> dict:
    try:
        langs = fetch_langs(timeout=timeout)
        _state.update(source="live", langs=langs, error="")
    except Exception as e:
        _state.update(source="fallback", langs=load_fallback(), error=str(e)[:120])
    return dict(_state)


def state() -> dict:
    return dict(_state)


def source() -> str:
    return _state.get("source", "none")


def langs() -> list:
    return list(_state.get("langs") or [])
