# -*- coding: utf-8 -*-
"""主题：配色、字体、DPI 缩放。只做"长什么样"，不含业务。

配色按 WCAG 2.1 计算对比度（相对 BG=#0e1218 / PANEL=#151b24）：
  正文 FG   #f2f6fb  17.4:1（AAA）
  次要 FG_DIM #aebccd  9.5:1（AAA）
  滚动条 slider 对轨道 3.0:1（非文本组件最低要求）
"""
import tkinter as tk
from tkinter import font as tkfont

BG = "#0e1218"
PANEL = "#151b24"
PANEL2 = "#222c3a"
BORDER = "#3a4759"
FG = "#f2f6fb"
FG_DIM = "#aebccd"
ACCENT = "#c9a227"
ACCENT_HI = "#e0bb4a"
LINK = "#5ba7f7"
NQ = "#5ac78a"
HQ = "#e8a33d"
ERR = "#e2706f"
WARN = "#e6d9a8"
DEAD = "#93a3b8"
SEL_BG = "#2c4666"
SEL_FG = "#ffffff"
ROW_ALT = "#131a23"

# 滚动条：轨道贴近背景但略亮，滑块明度拉到 3:1 以上
SCROLL_TROUGH = "#1a222d"
SCROLL_THUMB = "#5b6f88"
SCROLL_THUMB_HOVER = "#7389a4"
SCROLL_THUMB_PRESS = "#8fa4bd"
SCROLL_ARROW = "#93a6bd"
SCROLL_THICK = 16

# 次级按钮（v1.8 §9.6）：比面板亮一档、单像素描边，保证"看得出可点"但不抢主按钮
BTN_BG = "#33425a"
BTN_BG_HOVER = "#3d4f6b"
BTN_BG_PRESS = "#2a374a"
BTN_BORDER = "#5b7093"
BTN_BORDER_HOVER = "#7c94b8"
BTN_FG = "#f2f6fb"
BTN_DISABLED_BG = "#2a323e"
BTN_DISABLED_BORDER = "#3d4756"
BTN_DISABLED_FG = "#7d8899"
DANGER_BG = "#5a2b31"
DANGER_BG_HOVER = "#6d353d"
DANGER_BORDER = "#8f4a52"
DANGER_FG = "#ffd7da"

PREFERRED = ("Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", "Noto Sans CJK SC", "TkDefaultFont")
MONO_PREFERRED = ("Consolas", "Cascadia Mono", "Courier New")

FAMILY = "Segoe UI"
MONO = "Consolas"

# 字号（pt）：Tk 按系统 DPI 自动换算成物理像素，200% 缩放下 12pt ≈ 32px
SZ_BASE = 12
SZ_SMALL = 11
SZ_MONO = 10
SZ_H1 = 16
SZ_H2 = 13
ROW_H = 40          # 逻辑像素
# 窗口最小尺寸（逻辑像素）。v1.1：从 1040×720 降到 900×460，
# 让 200% 缩放下也能真正左右/上下收窗口（此前最小值几乎等于全屏）。
MIN_W = 900
MIN_H = 460
# 窄于该逻辑宽度时收起左上角大标题，把横向空间让给选择器与按钮（v1.1）
TITLE_MIN_W = 1000


def scale_of(root) -> float:
    """DPI 缩放系数：96 dpi = 1.0，200% 屏 = 2.0。"""
    try:
        return max(1.0, float(root.winfo_fpixels("1i")) / 96.0)
    except Exception:
        return 1.0


def pick_family(root, candidates) -> str:
    try:
        have = set(tkfont.families(root))
    except Exception:
        have = set()
    for c in candidates:
        if c in have:
            return c
    return candidates[-1]


def px(v: float, s: float) -> int:
    return int(round(v * s))


class Theme:
    """一次性构建字体与 ttk 样式。"""

    def __init__(self, root: tk.Misc):
        global FAMILY, MONO
        self.root = root
        # Tk 的 geometry 单位是物理像素；字体按 point 自动放大，故几何也按同一比例放大，
        # 两者同步后，200% 屏上的观感与 100% 屏一致。
        self.s = scale_of(root)
        FAMILY = pick_family(root, PREFERRED)
        MONO = pick_family(root, MONO_PREFERRED)
        f = tkfont.Font
        self.base = f(root=root, family=FAMILY, size=SZ_BASE)
        self.small = f(root=root, family=FAMILY, size=SZ_SMALL)
        self.bold = f(root=root, family=FAMILY, size=SZ_BASE, weight="bold")
        self.h1 = f(root=root, family=FAMILY, size=SZ_H1, weight="bold")
        self.h2 = f(root=root, family=FAMILY, size=SZ_H2, weight="bold")
        self.mono = f(root=root, family=MONO, size=SZ_MONO)
        self.num = f(root=root, family=MONO, size=SZ_MONO)
        self.row_h = px(ROW_H, self.s)
        self.apply()

    # ---------- 公共 ----------
    def font(self, key: str = "base"):
        return getattr(self, key)

    def apply(self) -> None:
        s = self.s
        r = self.root
        r.configure(bg=BG)
        r.option_add("*Font", self.base)
        r.option_add("*Background", PANEL)
        r.option_add("*Foreground", FG)
        r.option_add("*selectBackground", SEL_BG)
        r.option_add("*selectForeground", SEL_FG)
        r.option_add("*highlightThickness", 0)
        r.option_add("*Entry.background", PANEL2)
        r.option_add("*Entry.foreground", FG)
        r.option_add("*Entry.insertBackground", ACCENT)
        r.option_add("*TCombobox*Listbox.background", PANEL2)
        r.option_add("*TCombobox*Listbox.foreground", FG)
        r.option_add("*TCombobox*Listbox.selectBackground", SEL_BG)

        from tkinter import ttk
        st = ttk.Style(r)
        # Windows 的 vista 主题会忽略 scrollbar 的颜色配置，clam 才会吃 background/troughcolor
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass

        st.configure(".", background=PANEL, foreground=FG, font=self.base,
                     bordercolor=BORDER, darkcolor=PANEL, lightcolor=PANEL2,
                     troughcolor=SCROLL_TROUGH, focuscolor=ACCENT)
        st.configure("TFrame", background=PANEL)
        st.configure("TLabelframe", background=PANEL, foreground=FG_DIM)
        st.configure("Bg.TFrame", background=BG)
        st.configure("Panel.TFrame", background=PANEL)
        st.configure("Card.TFrame", background=PANEL2)
        st.configure("TLabel", background=PANEL, foreground=FG, font=self.base)
        st.configure("Bg.TLabel", background=BG, foreground=FG)
        st.configure("Dim.TLabel", background=PANEL, foreground=FG_DIM, font=self.small)
        st.configure("H1.TLabel", background=BG, foreground=FG, font=self.h1)
        st.configure("H2.TLabel", background=PANEL, foreground=FG, font=self.h2)
        st.configure("Gold.TLabel", background=PANEL, foreground=ACCENT, font=self.bold)
        st.configure("Nq.TLabel", background=PANEL, foreground=NQ, font=self.bold)
        st.configure("Hq.TLabel", background=PANEL, foreground=HQ, font=self.bold)

        btn_pad = (px(18, s), px(9, s))
        st.configure("TButton", padding=btn_pad, background=BTN_BG,
                     foreground=BTN_FG, borderwidth=px(1, s), bordercolor=BTN_BORDER,
                     focusthickness=0, font=self.bold, relief="solid")
        st.map("TButton",
               background=[("pressed", BTN_BG_PRESS), ("active", BTN_BG_HOVER),
                           ("disabled", BTN_DISABLED_BG)],
               bordercolor=[("active", BTN_BORDER_HOVER), ("disabled", BTN_DISABLED_BORDER)],
               foreground=[("disabled", BTN_DISABLED_FG)])
        st.configure("Danger.TButton", background=DANGER_BG, foreground=DANGER_FG,
                     bordercolor=DANGER_BORDER, padding=(px(14, s), px(7, s)))
        st.map("Danger.TButton",
               background=[("pressed", "#4d2429"), ("active", DANGER_BG_HOVER)],
               bordercolor=[("active", "#a85c65")])
        st.configure("Accent.TButton", background=ACCENT, foreground="#161208",
                     font=self.bold, padding=(px(26, s), px(11, s)))
        st.map("Accent.TButton",
               background=[("pressed", "#a8871f"), ("active", ACCENT_HI),
                           ("disabled", "#3a3a30")],
               foreground=[("disabled", "#77776a")])
        st.configure("Ghost.TButton", background=PANEL, foreground=FG_DIM,
                     padding=(px(12, s), px(6, s)), font=self.small)
        st.map("Ghost.TButton",
               background=[("active", PANEL2)], foreground=[("active", FG)])

        field_pad = (px(10, s), px(7, s))
        st.configure("TEntry", fieldbackground=PANEL2, foreground=FG,
                     insertcolor=ACCENT, bordercolor=BORDER, lightcolor=BORDER,
                     darkcolor=PANEL2, padding=field_pad)
        st.map("TEntry", bordercolor=[("focus", ACCENT)])
        st.configure("TCombobox", fieldbackground=PANEL2, background=PANEL2,
                     foreground=FG, arrowcolor=SCROLL_ARROW, bordercolor=BORDER,
                     lightcolor=PANEL2, darkcolor=PANEL2, padding=field_pad)
        st.map("TCombobox",
               fieldbackground=[("readonly", PANEL2), ("disabled", PANEL)],
               foreground=[("disabled", "#6b7686")],
               bordercolor=[("focus", ACCENT), ("hover", "#4d5f75")],
               arrowcolor=[("active", ACCENT)])

        st.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
        st.configure("TNotebook.Tab", background=BG, foreground=FG_DIM,
                     padding=(px(20, s), px(10, s)), borderwidth=0, font=self.base)
        st.map("TNotebook.Tab",
               background=[("selected", PANEL), ("active", "#1a222d")],
               foreground=[("selected", ACCENT), ("active", FG)],
               expand=[("selected", (0, 0, 0, 0))])

        st.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                     foreground=FG, borderwidth=0, rowheight=self.row_h, font=self.base)
        st.map("Treeview", background=[("selected", SEL_BG)], foreground=[("selected", SEL_FG)])
        st.configure("Treeview.Heading", background=PANEL2, foreground=FG_DIM,
                     borderwidth=0, relief="flat", font=self.small,
                     padding=(px(8, s), px(7, s)))
        st.map("Treeview.Heading", background=[("active", "#2c3849")], foreground=[("active", ACCENT)])
        st.configure("TSeparator", background=BORDER)

        # 滚动条：轨道 vs 滑块 3.0:1，箭头 6.0:1
        thick = px(SCROLL_THICK, s)
        st.configure("Vertical.TScrollbar", background=SCROLL_THUMB,
                     troughcolor=SCROLL_TROUGH, bordercolor=SCROLL_TROUGH,
                     arrowcolor=SCROLL_ARROW, lightcolor=SCROLL_THUMB,
                     darkcolor=SCROLL_THUMB, width=thick, arrowsize=px(12, s))
        st.map("Vertical.TScrollbar",
               background=[("pressed", SCROLL_THUMB_PRESS), ("active", SCROLL_THUMB_HOVER)],
               arrowcolor=[("active", "#ffffff")])
        st.configure("Horizontal.TScrollbar", background=SCROLL_THUMB,
                     troughcolor=SCROLL_TROUGH, bordercolor=SCROLL_TROUGH,
                     arrowcolor=SCROLL_ARROW, lightcolor=SCROLL_THUMB,
                     darkcolor=SCROLL_THUMB, width=thick, arrowsize=px(12, s))
        st.map("Horizontal.TScrollbar",
               background=[("pressed", SCROLL_THUMB_PRESS), ("active", SCROLL_THUMB_HOVER)],
               arrowcolor=[("active", "#ffffff")])

        st.configure("TPanedwindow", background=BG)
        st.configure("Sash", sashthickness=px(8, s), gripcount=0)
