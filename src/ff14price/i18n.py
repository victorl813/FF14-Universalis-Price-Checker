# -*- coding: utf-8 -*-
"""界面文案表：7 语言，缺键回退 en，再回退键名。物品名不在此模块。"""
import json
import os

from . import paths

_table = {}
_lang = "chs"
FALLBACK = "en"


def load() -> None:
    global _table
    p = os.path.join(paths.data_dir(), "i18n.json")
    try:
        with open(p, "r", encoding="utf-8") as f:
            _table = json.load(f).get("table", {})
    except (OSError, ValueError):
        _table = {}


def set_lang(code: str) -> None:
    global _lang
    _lang = code if code in _table else ("chs" if "chs" in _table else FALLBACK)


def current() -> str:
    return _lang


def languages() -> list:
    return list(_table.keys())


def t(key: str, **fmt) -> str:
    row = _table.get(_lang) or {}
    val = row.get(key)
    if val is None:
        val = (_table.get(FALLBACK) or {}).get(key, key)
    if fmt:
        try:
            return val.format(**fmt)
        except (KeyError, IndexError, ValueError):
            return val
    return val
