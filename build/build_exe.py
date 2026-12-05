# -*- coding: utf-8 -*-
"""打包成单文件 exe（onefile / 无控制台 / asInvoker）。

用法：python build/build_exe.py
产物：dist/FF14universalis物价查询.exe
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NAME = "FF14universalis物价查询"


def main() -> int:
    manifest = os.path.join(HERE, "app.manifest")
    if not os.path.isfile(manifest):
        print("缺少 %s" % manifest)
        return 2

    dist = os.path.join(ROOT, "dist")
    work = os.path.join(HERE, "work")
    for p in (dist, work):
        shutil.rmtree(p, ignore_errors=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--distpath", dist,
        "--workpath", work,
        os.path.join(HERE, "pyi.spec"),
    ]
    print(" ".join(cmd))
    rc = subprocess.call(cmd, cwd=ROOT)
    if rc != 0:
        return rc

    exe = os.path.join(dist, NAME + ".exe")
    if os.path.isfile(exe):
        print("产物：%s（%.1f MB）" % (exe, os.path.getsize(exe) / 1048576.0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
