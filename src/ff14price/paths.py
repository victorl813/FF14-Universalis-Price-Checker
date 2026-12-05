# -*- coding: utf-8 -*-
"""程序目录与运行产物目录。禁止在源码里写绝对路径。"""
import os
import shutil
import sys
import time

def app_dir() -> str:
    """程序所在目录：打包后为 exe 目录，开发时为 src 的上一级。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def data_dir() -> str:
    """静态数据目录：按 exe 旁、_internal、onefile 解包目录依次查找。"""
    mei = getattr(sys, "_MEIPASS", "") or ""
    cands = [
        os.path.join(app_dir(), "data"),
        os.path.join(app_dir(), "_internal", "data"),
        os.path.join(mei, "_internal", "data") if mei else "",
        os.path.join(mei, "data") if mei else "",
    ]
    for p in cands:
        if p and os.path.isdir(p):
            return p
    return cands[0]

def tmp_dir(kind: str = "") -> str:
    p = os.path.join(app_dir(), "tmp")
    if kind:
        p = os.path.join(p, kind)
    os.makedirs(p, exist_ok=True)
    return p

def ensure_tmp() -> None:
    for k in ("", "logs", "cache"):
        tmp_dir(k)

def clean_tmp() -> int:
    """清空 tmp 下所有内容，返回删除的条目数。保留 tmp 目录本身。"""
    root = os.path.join(app_dir(), "tmp")
    if not os.path.isdir(root):
        return 0
    n = 0
    for attempt in range(3):
        failed = False
        for name in os.listdir(root):
            p = os.path.join(root, name)
            try:
                if os.path.isdir(p) and not os.path.islink(p):
                    shutil.rmtree(p, ignore_errors=False)
                else:
                    os.remove(p)
                n += 1
            except OSError:
                failed = True
        if not failed:
            break
        time.sleep(0.2)
    return n

def user_file(name: str) -> str:
    """用户数据文件（config.json / favorites.json），放在程序目录，不受 tmp 清理影响。"""
    return os.path.join(app_dir(), name)
