# -*- coding: utf-8 -*-
"""服务器(region) ↔ 大区(DC) 映射。数据来自随包 data/dc_worlds.json。"""
import json
import os

from . import paths
from .models import DcInfo, Server

DISPLAY = {
    "中国": "国服",
    "한국": "韩服",
    "繁中服": "繁中服",
    "Japan": "日服",
    "North-America": "美服",
    "Europe": "欧服",
    "Oceania": "澳服",
}
ORDER = ["中国", "한국", "繁中服", "Japan", "North-America", "Europe", "Oceania"]
DEFAULT_REGION = "中国"
ALL_DC = "全部"

_regions = None


def _load() -> dict:
    global _regions
    if _regions is not None:
        return _regions
    p = os.path.join(paths.data_dir(), "dc_worlds.json")
    try:
        with open(p, "r", encoding="utf-8") as f:
            _regions = json.load(f).get("regions", {})
    except (OSError, ValueError):
        _regions = {}
    return _regions


def reload() -> None:
    global _regions
    _regions = None


def servers() -> list:
    regs = _load()
    out = []
    for raw in ORDER:
        if raw in regs:
            out.append(Server(raw=raw, display=DISPLAY.get(raw, raw), dc_count=len(regs[raw])))
    for raw in regs:
        if raw not in ORDER:
            out.append(Server(raw=raw, display=DISPLAY.get(raw, raw), dc_count=len(regs[raw])))
    return out


def region_display(raw: str) -> str:
    return DISPLAY.get(raw, raw)


def dcs_of(region: str) -> list:
    return [DcInfo(name=d["name"], world_count=int(d.get("world_count") or 0))
            for d in _load().get(region, [])]


def dc_names(region: str) -> list:
    return [d.name for d in dcs_of(region)]


def default_region() -> str:
    regs = _load()
    if DEFAULT_REGION in regs:
        return DEFAULT_REGION
    return next(iter(regs), "") if regs else ""


def resolve(region: str, dc: str) -> list:
    names = dc_names(region)
    if not dc or dc == ALL_DC:
        return names
    return [dc] if dc in names else []
