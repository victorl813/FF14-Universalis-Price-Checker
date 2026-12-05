# -*- coding: utf-8 -*-
"""PyInstaller 规格文件：onefile / 无控制台 / asInvoker。

VCRUNTIME140.dll 与 MSVCP140.dll 不打包，运行时由 Windows 系统目录提供
（本机 System32 已有；排除它们可避开本机解包阶段的拦截）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(SPEC))
ROOT = os.path.dirname(HERE)
SKIP = ("vcruntime140", "msvcp140")

a = Analysis(
    [os.path.join(ROOT, "run.pyw")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=[],
    datas=[
        (os.path.join(ROOT, "data"), "data"),
        (os.path.join(sys.base_prefix, "tcl", "tcl8.6"), "tcl8.6"),
        (os.path.join(sys.base_prefix, "tcl", "tk8.6"), "tk8.6"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
a.binaries = [b for b in a.binaries if not b[0].lower().startswith(SKIP)]

print("DATAS", len(a.datas), "BIN", len(a.binaries))

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="FF14universalis物价查询",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(ROOT, "data", "app.ico"),
    manifest=os.path.join(HERE, "app.manifest"),
)
