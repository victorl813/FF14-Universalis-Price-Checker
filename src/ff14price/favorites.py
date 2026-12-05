# -*- coding: utf-8 -*-
"""收藏持久化：程序目录 favorites.json，原子写，唯一键 (item_id, region, dc)。"""
import json
import os
import shutil
import time

from . import paths
from .models import AddManyResult, Favorite

MAX_ITEMS = 200
_version = 2
# 内置默认分类（v1.2）：与 FF14 物品大类对齐，新建收藏默认落在「未分类」
DEFAULT_CATEGORIES = ("材料", "装备", "消耗品", "家具", "坐骑宠物", "其他")
UNSORTED = "未分类"
MAX_CAT_LEN = 12


def path() -> str:
    return paths.user_file("favorites.json")


def _read_raw():
    try:
        with open(path(), "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return "CORRUPT"


def load() -> list:
    raw = _read_raw()
    if raw is None:
        return []
    if raw == "CORRUPT":
        try:
            shutil.copyfile(path(), path() + ".bad-" + time.strftime("%Y%m%d-%H%M%S"))
        except OSError:
            pass
        return []
    out = []
    for x in (raw.get("items") or []):
        try:
            out.append(Favorite(item_id=int(x["item_id"]), item_name=str(x.get("item_name") or ""),
                                region=str(x.get("region") or ""), dc=str(x.get("dc") or "全部"),
                                created_at=str(x.get("created_at") or ""),
                                category=str(x.get("category") or "")))
        except (KeyError, TypeError, ValueError):
            continue
    out.sort(key=lambda f: f.created_at, reverse=True)
    return out


def _write(items: list, extra: dict = None) -> bool:
    tmp = path() + ".tmp"
    if extra is None:
        # 增删条目时保留用户自定义分类表，不能因为写条目就把分类抹掉
        extra = {"categories": custom_categories()}
    payload = {"version": _version, "items": [
        {"item_id": f.item_id, "item_name": f.item_name, "region": f.region,
         "dc": f.dc, "created_at": f.created_at, "category": f.category or ""}
        for f in items]}
    if extra:
        payload.update(extra)
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path())
        return True
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


# ---------------------------------------------------------------- 分类（v1.2）
def load_categories() -> list:
    """内置默认分类在前，自定义分类在后；去重、保序。"""
    raw = _read_raw()
    custom = []
    if isinstance(raw, dict):
        for x in (raw.get("categories") or []):
            name = str(x or "").strip()
            if name and name != UNSORTED and name not in custom:
                custom.append(name)
    out = list(DEFAULT_CATEGORIES)
    for name in custom:
        if name not in out:
            out.append(name)
    return out


def custom_categories() -> list:
    raw = _read_raw()
    if not isinstance(raw, dict):
        return []
    out = []
    for x in (raw.get("categories") or []):
        name = str(x or "").strip()
        if name and name not in UNSORTED and name not in DEFAULT_CATEGORIES and name not in out:
            out.append(name)
    return out


def _save_custom(names: list) -> bool:
    """只改分类表，不动条目；沿用当前条目的整表重写以保持单文件一致性。"""
    return _write(load(), {"categories": list(names)})


def add_category(name: str) -> str:
    """新建自定义分类：ok / existed / bad。"""
    name = (name or "").strip()
    if not name or len(name) > MAX_CAT_LEN or name == UNSORTED:
        return "bad"
    if name in load_categories():
        return "existed"
    names = custom_categories()
    names.append(name)
    return "ok" if _save_custom(names) else "error"


def remove_category(name: str) -> int:
    """删除自定义分类，其下条目回到「未分类」；返回受影响的条目数，-1 表示失败。

    内置默认分类不能删除（返回 -2），避免用户把默认标签删光。
    """
    name = (name or "").strip()
    if not name or name in DEFAULT_CATEGORIES:
        return -2
    names = [n for n in custom_categories() if n != name]
    items = load()
    moved = 0
    for f in items:
        if f.category == name:
            f.category = ""
            moved += 1
    return moved if _write(items, {"categories": names}) else -1


def set_category(key, name: str) -> bool:
    """给某个收藏改分类；name 为空或「未分类」表示清空分类。"""
    name = (name or "").strip()
    if name == UNSORTED:
        name = ""
    items = load()
    hit = False
    for f in items:
        if f.key == key:
            f.category = name
            hit = True
            break
    if not hit:
        return False
    return _write(items, {"categories": custom_categories()})


def counts_by_category(items: list = None) -> dict:
    items = load() if items is None else items
    out = {UNSORTED: 0}
    for name in load_categories():
        out[name] = 0
    for f in items:
        key = f.category or UNSORTED
        out[key] = out.get(key, 0) + 1
    return out



def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def contains(items: list, key) -> bool:
    return any(f.key == key for f in items)


def add(fav: Favorite) -> str:
    items = load()
    if contains(items, fav.key):
        return "existed"
    if len(items) >= MAX_ITEMS:
        return "rejected"
    items.insert(0, fav)
    return "ok" if _write(items) else "error"


def add_many(favs: list) -> AddManyResult:
    res = AddManyResult()
    items = load()
    for f in favs:
        if contains(items, f.key):
            res.existed += 1
            continue
        if len(items) >= MAX_ITEMS:
            res.rejected += 1
            continue
        items.insert(0, f)
        res.added += 1
    if res.added and not _write(items):
        res.rejected += res.added
        res.added = 0
    return res


def remove(key) -> bool:
    items = [f for f in load() if f.key != key]
    return _write(items)


def clear_all() -> int:
    """清空全部收藏，返回清掉前的条数。文件保留为空表，便于随后继续收藏。"""
    n = len(load())
    return n if _write([]) else -1

