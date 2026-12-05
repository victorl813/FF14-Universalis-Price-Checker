# -*- coding: utf-8 -*-
"""开发期启动入口（交付形态为 exe，不使用 .bat）。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from ff14price.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
