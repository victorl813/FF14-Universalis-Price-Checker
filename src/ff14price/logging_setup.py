# -*- coding: utf-8 -*-
"""日志落到 tmp/logs，轮转 2MB × 3，程序结束随 tmp 清理。"""
import logging
import logging.handlers
import os

from . import paths

_configured = False

def setup(level: int = logging.INFO) -> logging.Logger:
    global _configured
    log = logging.getLogger("ff14price")
    if _configured:
        return log
    log.setLevel(level)
    try:
        path = os.path.join(paths.tmp_dir("logs"), "app.log")
        h = logging.handlers.RotatingFileHandler(path, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
        log.addHandler(h)
    except OSError:
        pass
    _configured = True
    return log

def get(name: str = "") -> logging.Logger:
    return logging.getLogger("ff14price" + ("." + name if name else ""))


def shutdown() -> None:
    """关闭并移除本程序的日志处理器，便于随后清理 tmp。"""
    log = logging.getLogger("ff14price")
    for h in list(log.handlers):
        try:
            h.flush()
            h.close()
        except Exception:
            pass
        log.removeHandler(h)
