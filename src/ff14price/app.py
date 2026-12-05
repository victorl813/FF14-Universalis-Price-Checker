# -*- coding: utf-8 -*-
"""程序入口编排：DPI、单实例、日志、清理。不含界面细节。"""
import ctypes
import tkinter as tk

from . import config, favorites, i18n, item_index, logging_setup, paths, scope_resolver
from .ui.app_window import TITLE, AppWindow

MUTEX_NAME = "Local\\FF14universalisPriceQuery"   # 不带版本号：各版本共用一个实例锁
VERSION = "1.4"
ERROR_ALREADY_EXISTS = 183


def set_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def focus_existing() -> None:
    try:
        u32 = ctypes.windll.user32
        hwnd = u32.FindWindowW(None, TITLE)
        if hwnd:
            u32.ShowWindow(hwnd, 9)          # SW_RESTORE
            u32.SetForegroundWindow(hwnd)
    except Exception:
        pass


class SingleInstance:
    def __init__(self):
        self._handle = None

    def acquire(self) -> bool:
        try:
            k32 = ctypes.windll.kernel32
            self._handle = k32.CreateMutexW(None, False, MUTEX_NAME)
            return k32.GetLastError() != ERROR_ALREADY_EXISTS
        except Exception:
            return True

    def release(self) -> None:
        try:
            if self._handle:
                ctypes.windll.kernel32.CloseHandle(self._handle)
                self._handle = None
        except Exception:
            pass


def main() -> int:
    set_dpi_awareness()
    # 本软件按 asInvoker 运行，不请求 UAC 提权（报告 v1.6 §6.2）。

    inst = SingleInstance()
    if not inst.acquire():
        focus_existing()
        return 0

    paths.ensure_tmp()
    paths.clean_tmp()
    logging_setup.setup()
    log = logging_setup.get("app")
    log.info("启动 v%s", VERSION)

    scope_resolver.reload()
    favorites.load()
    i18n.load()
    item_index.load()
    cfg = config.load()
    if not cfg.region:
        cfg.region = scope_resolver.default_region()

    root = tk.Tk()
    root.report_callback_exception = _report_exception(root)
    win = AppWindow(root, cfg, max_tabs=cfg.max_tabs)

    def on_close():
        log.info("退出")
        try:
            for t in list(win.tabs):
                if t.job:
                    t.job.cancel()
        except Exception:
            pass
        try:
            config.save(cfg)
        except Exception:
            log.exception("保存配置失败")
        try:
            root.destroy()
        finally:
            logging_setup.shutdown()
            paths.clean_tmp()
            inst.release()
            log.info("已清理运行产物")

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()
    return 0


def _report_exception(root):
    log = logging_setup.get("app")

    def handler(exc, val, tb):
        log.exception("界面回调异常", exc_info=(exc, val, tb))

    return handler
