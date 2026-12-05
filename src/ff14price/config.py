# -*- coding: utf-8 -*-
"""config.json 读写。默认值与校验集中在此，界面不自行兜底。"""
import json
import os
from dataclasses import asdict, dataclass, field

from . import paths

DEFAULTS = dict(lang="chs", region="中国", dc="全部", show_limit=50, max_tabs=8,
                concurrency=3, rate=10.0, timeout=20, listings=50)

@dataclass
class Config:
    lang: str = "chs"
    region: str = "中国"
    dc: str = "全部"
    show_limit: int = 50
    max_tabs: int = 8
    concurrency: int = 3
    rate: float = 10.0
    timeout: int = 20
    listings: int = 50


def path() -> str:
    return paths.user_file("config.json")


def load() -> Config:
    cfg = Config()
    try:
        with open(path(), "r", encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return cfg
    if not isinstance(raw, dict):
        return cfg
    for k, default in DEFAULTS.items():
        v = raw.get(k, default)
        cur = getattr(cfg, k)
        if isinstance(cur, bool):
            setattr(cfg, k, bool(v))
        elif isinstance(cur, int) and not isinstance(cur, bool):
            try:
                setattr(cfg, k, int(v))
            except (TypeError, ValueError):
                setattr(cfg, k, default)
        elif isinstance(cur, float):
            try:
                setattr(cfg, k, float(v))
            except (TypeError, ValueError):
                setattr(cfg, k, default)
        else:
            setattr(cfg, k, str(v) if v is not None else default)
    cfg.show_limit = max(1, min(200, cfg.show_limit))
    cfg.max_tabs = max(1, min(20, cfg.max_tabs))
    cfg.concurrency = max(1, min(5, cfg.concurrency))
    cfg.listings = max(1, min(200, cfg.listings))
    return cfg


def save(cfg: Config) -> bool:
    tmp = path() + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(cfg), f, ensure_ascii=False, indent=1)
        os.replace(tmp, path())
        return True
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False
