# -*- coding: utf-8 -*-
"""本地物品名表：装载、检索、按语言取名字。不发起网络请求。

语言是检索维度（报告 v1.8 §3.1.2）：
  - 搜索只在「当前语言」的名称表内匹配，与 universalis.app 行为一致；
  - ko / tc 无公开名称源，复用英文表并标记为回退；
  - 表缺失时回退中文表，由上层标注来源。
"""
import json
import os

from . import paths
from .models import ItemInfo

# 语言 -> 数据文件；ko / tc 复用英文表（XIVAPI 对这两语言返回 400）
FILE_OF = {
    "chs": "items.json",
    "en": "items_en.json",
    "ja": "items_ja.json",
    "de": "items_de.json",
    "fr": "items_fr.json",
    "ko": "items_en.json",
    "tc": "items_en.json",
}
FALLBACK_FOR = {"ko": "en", "tc": "en"}

_items = {}        # id -> {"n": 中文名, "c": 分类}
_tables = {}       # lang -> {id: name}
_cats = {}         # id -> 分类
_lang = "chs"
_loaded = False


def _read_names(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        names = raw.get("names") or {}
        return {int(k): v for k, v in names.items()}
    except (OSError, ValueError):
        return {}


def load() -> int:
    """装载中文表（含分类）与其余语言的名字表。返回可交易物品数。"""
    global _items, _tables, _cats, _loaded
    if _loaded:
        return len(_items)
    base = paths.data_dir()
    try:
        with open(os.path.join(base, "items.json"), "r", encoding="utf-8") as f:
            raw = json.load(f)
        recs = raw.get("items") or {}
        _items = {int(k): v for k, v in recs.items()}
    except (OSError, ValueError):
        _items = {}
    _cats = {iid: rec.get("c", "") for iid, rec in _items.items()}
    _tables = {"chs": {iid: rec.get("n", "") for iid, rec in _items.items()}}
    for lang, fn in FILE_OF.items():
        if lang == "chs" or lang in _tables:
            continue
        names = _read_names(os.path.join(base, fn))
        if names:
            _tables[lang] = names
    _loaded = True
    return len(_items)


def loaded_langs() -> list:
    return sorted(_tables.keys())


def has_table(lang: str) -> bool:
    """该语言是否有独立名称表（ko / tc 复用英文表，返回 False）。"""
    return lang in _tables and lang not in FALLBACK_FOR


def table_of(lang: str) -> dict:
    """按语言取表；缺表回退中文表。"""
    if lang in _tables:
        return _tables[lang]
    if FALLBACK_FOR.get(lang) in _tables:
        return _tables[FALLBACK_FOR[lang]]
    return _tables.get("chs") or {}


def set_lang(code: str) -> None:
    global _lang
    _lang = code or "chs"


def current() -> str:
    return _lang


def count() -> int:
    return len(_items)


def name_of(item_id: int) -> str:
    return table_of(_lang).get(int(item_id), "") or ""


def name_in(item_id: int, lang: str) -> str:
    return table_of(lang).get(int(item_id), "") or ""


def category_of(item_id: int) -> str:
    return _cats.get(int(item_id), "")


def by_id(item_id: int):
    iid = int(item_id)
    if iid not in _items:
        return None
    return ItemInfo(item_id=iid, name=name_of(iid), category=category_of(iid))


def is_marketable(item_id: int) -> bool:
    return int(item_id) in _items


def _score(needle, name):
    """3=完全相等 2=前缀 1=包含 0=不匹配"""
    low = name.lower()
    if low == needle:
        return 3
    if low.startswith(needle):
        return 2
    if needle in low:
        return 1
    return 0


def search(q: str, limit: int = 30) -> list:
    """只在当前语言表内检索（报告 v1.8 §3.1.2 R2）。"""
    q = (q or "").strip().lstrip("#\uff03").strip()
    if not q:
        return []
    if q.isdigit():
        info = by_id(int(q))
        return [info] if info else []
    needle = q.lower()
    table = table_of(_lang)
    exact, prefix, contains = [], [], []
    for iid, nm in table.items():
        if not nm or iid not in _items:
            continue
        sc = _score(needle, nm)
        if sc == 3:
            exact.append((len(nm), iid))
        elif sc == 2:
            prefix.append((len(nm), iid))
        elif sc == 1:
            contains.append((len(nm), iid))
        if len(exact) + len(prefix) + len(contains) > 600:
            break
    out = []
    for bucket in (exact, prefix, contains):
        bucket.sort(key=lambda t: (t[0], t[1]))
        for _ln, iid in bucket:
            out.append(ItemInfo(item_id=iid, name=table_of(_lang)[iid], category=_cats.get(iid, "")))
            if len(out) >= limit:
                return out
    return out


def probe_langs(q: str, limit: int = 3) -> list:
    """跨语言探测：在其他已装载语言表内找同名物品，只用于提示（§4.1）。

    返回 [(lang, item_id, name)]，按 完全相等 > 前缀 > 包含 排序，每种语言最多一条。
    """
    q = (q or "").strip().lstrip("#\uff03").strip()
    if not q or q.isdigit():
        return []
    needle = q.lower()
    hits = []
    for lang in _tables:
        if lang == _lang or lang in FALLBACK_FOR:
            continue  # ko / tc 与 en 同表，重复提示无意义
        best = None
        for iid, nm in _tables[lang].items():
            if not nm or iid not in _items:
                continue
            sc = _score(needle, nm)
            if not sc:
                continue
            key = (-sc, len(nm), iid)
            if best is None or key < best[0]:
                best = (key, iid, nm)
                if sc == 3:
                    break
        if best is not None:
            hits.append((-best[0][0], best[1], lang, best[2]))
    hits.sort(key=lambda t: (-t[0], t[1]))
    return [(lang, iid, nm) for _sc, iid, lang, nm in hits[:limit]]
