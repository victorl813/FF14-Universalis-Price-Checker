# -*- coding: utf-8 -*-
"""主窗口：标签栏、收藏栏、查询调度、状态栏。所有跨线程回调在此 marshal。"""
import os
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from .. import cache, favorites, http_client, i18n, item_index, lang_sync, logging_setup, paths, query_service, scope_resolver
from ..models import Favorite, TabState
from . import theme as TH
from .tab_view import TabView, fmt_age, age_tag

TITLE = "FF14universalis物价查询 · 1.4"


class AppWindow:
    def __init__(self, root: tk.Tk, cfg, max_tabs=8):
        self.root = root
        self.cfg = cfg
        self.max_tabs = max_tabs
        self.th = TH.Theme(root)
        self.limiter = http_client.RateLimiter(cfg.rate)
        self.ttl = cache.TtlCache()
        self.tabs = []          # list[TabState]
        self.views = {}         # tab_id -> TabView
        self.active = None
        self._next_id = 1
        self._toast_job = None
        self._screen = (0, 0)
        self._screen_job = None
        self.fav_items = []
        self._cat_ui = None      # 分类管理窗的句柄（非模态，v1.3）
        self._build()
        self._load_langs()
        self.open_tab(cfg.region, cfg.dc, activate=True)

    # ------------------------------------------------------------------ 构建
    def _build(self) -> None:
        s = self.th.s
        r = self.root
        r.title(TITLE)
        r.configure(bg=TH.BG)
        self._set_icon()
        self._size_window()
        r.bind("<Configure>", self._watch_screen, add="+")
        r.bind("<Configure>", self._watch_width, add="+")

        r.columnconfigure(0, weight=1)
        r.rowconfigure(1, weight=1)

        head = ttk.Frame(r, style="Bg.TFrame")
        head.grid(row=0, column=0, columnspan=2, sticky="ew", padx=TH.px(16, s), pady=(TH.px(12, s), TH.px(4, s)))
        head.columnconfigure(1, weight=1)

        self.lbl_title = ttk.Label(head, text="FF14universalis物价查询", style="H1.TLabel")
        self.lbl_title.grid(row=0, column=0, sticky="w")
        right = ttk.Frame(head, style="Bg.TFrame")
        right.grid(row=0, column=2, sticky="e")
        ttk.Label(right, text="语言", style="Bg.TLabel", foreground=TH.FG_DIM).grid(row=0, column=0, padx=(0, TH.px(6, s)))
        self.cb_lang = ttk.Combobox(right, state="readonly", width=12, font=self.th.base)
        self.cb_lang.grid(row=0, column=1, padx=(0, TH.px(14, s)))
        self.cb_lang.bind("<<ComboboxSelected>>", self._on_lang)
        ttk.Button(right, text="+ 新建标签", style="TButton",
                   command=self._on_new_tab).grid(row=0, column=2, padx=(0, TH.px(6, s)))
        ttk.Button(right, text="× 关闭标签", style="TButton",
                   command=self._on_close_tab).grid(row=0, column=3, padx=(0, TH.px(6, s)))
        ttk.Button(right, text="收藏全部标签", style="TButton",
                   command=self._on_fav_all).grid(row=0, column=4, padx=(0, TH.px(6, s)))
        ttk.Button(right, text="★ 收藏夹", style="TButton",
                   command=self.toggle_fav_panel).grid(row=0, column=5)

        self.nb = ttk.Notebook(r)
        self.nb.grid(row=1, column=0, sticky="nsew", padx=(TH.px(16, s), TH.px(8, s)), pady=(0, 0))
        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.nb.bind("<Button-2>", self._on_tab_middle)      # 中键关闭标签
        self.root.bind_all("<Control-w>", self._on_ctrl_w)
        self.root.bind_all("<Control-W>", self._on_ctrl_w)

        self._build_favorites(r)

        status = ttk.Frame(r, style="Bg.TFrame")
        status.grid(row=2, column=0, columnspan=2, sticky="ew", padx=TH.px(16, s), pady=(TH.px(4, s), TH.px(8, s)))
        status.columnconfigure(0, weight=1)
        self.lbl_status = ttk.Label(status, text="就绪", style="Bg.TLabel", foreground=TH.FG_DIM,
                                    font=self.th.small)
        self.lbl_status.grid(row=0, column=0, sticky="w")
        self.lbl_lang = ttk.Label(status, text="", style="Bg.TLabel", foreground=TH.FG_DIM,
                                  font=self.th.small)
        self.lbl_lang.grid(row=0, column=1, sticky="e")

    def _build_favorites(self, r) -> None:
        s = self.th.s
        box = ttk.Frame(r, style="Panel.TFrame")
        box.grid(row=1, column=1, sticky="nsew", padx=(0, TH.px(16, s)), pady=(0, 0))
        self.fav_box = box
        box.grid_remove()
        box.columnconfigure(0, weight=1)
        box.rowconfigure(3, weight=1)
        bar = ttk.Frame(box, style="Panel.TFrame")
        bar.grid(row=0, column=0, sticky="ew", padx=TH.px(8, s), pady=TH.px(6, s))
        bar.columnconfigure(0, weight=1)
        ttk.Label(bar, text="收藏", style="H2.TLabel").grid(row=0, column=0, sticky="w")
        self.lbl_fav_n = ttk.Label(bar, text="0", style="Dim.TLabel")
        self.lbl_fav_n.grid(row=0, column=1)
        ttk.Button(bar, text="删除", style="Ghost.TButton",
                   command=self._remove_fav).grid(row=0, column=2, padx=(TH.px(6, s), 0))
        ttk.Button(bar, text="清空全部", style="Danger.TButton",
                   command=self._clear_favs).grid(row=0, column=3, padx=(TH.px(6, s), 0))

        # 搜索行（v1.2）：物品名 / 物品 ID / 大区 / 分类 任意子串，输入即时过滤
        srow = ttk.Frame(box, style="Panel.TFrame")
        srow.grid(row=1, column=0, sticky="ew", padx=TH.px(8, s), pady=(0, TH.px(6, s)))
        srow.columnconfigure(1, weight=1)
        ttk.Label(srow, text="搜索", style="Dim.TLabel").grid(row=0, column=0, padx=(0, TH.px(6, s)))
        self.ent_fav = ttk.Entry(srow, font=self.th.base)
        self.ent_fav.grid(row=0, column=1, sticky="ew")
        self.ent_fav.bind("<KeyRelease>", self._on_fav_search)
        self.ent_fav.bind("<Escape>", self._clear_fav_search)
        ttk.Button(srow, text="×", style="Ghost.TButton", width=2,
                   command=self._clear_fav_search).grid(row=0, column=2, padx=(TH.px(4, s), 0))

        # 分类行（v1.2）：左侧筛选，右侧管理
        crow = ttk.Frame(box, style="Panel.TFrame")
        crow.grid(row=2, column=0, sticky="ew", padx=TH.px(8, s), pady=(0, TH.px(6, s)))
        crow.columnconfigure(1, weight=1)
        ttk.Label(crow, text="分类", style="Dim.TLabel").grid(row=0, column=0, padx=(0, TH.px(6, s)))
        self.cb_cat = ttk.Combobox(crow, state="readonly", font=self.th.base, width=9)
        self.cb_cat.grid(row=0, column=1, sticky="ew")
        self.cb_cat.bind("<<ComboboxSelected>>", self._on_cat_filter)
        ttk.Button(crow, text="分类…", style="Ghost.TButton",
                   command=self._manage_categories).grid(row=0, column=2, padx=(TH.px(4, s), 0))
        self._refresh_cat_values()

        wrap = ttk.Frame(box, style="Panel.TFrame")
        wrap.grid(row=3, column=0, sticky="nsew", padx=TH.px(8, s), pady=(0, TH.px(8, s)))
        wrap.columnconfigure(0, weight=1)
        wrap.rowconfigure(0, weight=1)
        self.fav_tree = ttk.Treeview(wrap, columns=("name", "cat", "dc"), show="tree headings",
                                     selectmode="browse")
        self.fav_tree.heading("#0", text="物品", anchor="w")
        self.fav_tree.column("#0", width=TH.px(104, s), minwidth=TH.px(72, s), stretch=True, anchor="w")
        self.fav_tree.heading("name", text="")
        self.fav_tree.column("name", width=0, minwidth=0, stretch=False)
        self.fav_tree.heading("cat", text="分类", anchor="w")
        self.fav_tree.column("cat", width=TH.px(76, s), minwidth=TH.px(52, s), anchor="w")
        self.fav_tree.heading("dc", text="大区", anchor="w")
        self.fav_tree.column("dc", width=TH.px(60, s), minwidth=TH.px(44, s), anchor="w")
        self.fav_tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.fav_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.fav_tree.configure(yscrollcommand=sb.set)
        self.fav_tree.bind("<Double-1>", self._open_fav)
        self.fav_tree.bind("<<TreeviewSelect>>", self._on_fav_select, add="+")
        self.reload_favorites()

    def _on_fav_select(self, _evt=None) -> None:
        """收藏列表选中变化 → 若分类窗开着，同步「待分类」提示与按钮标题。"""
        ui = getattr(self, "_cat_ui", None)
        if not ui:
            return
        try:
            if not ui["top"].winfo_exists():
                self._cat_ui = None
                return
            ui["sync"]()
        except Exception:
            self._cat_ui = None

    # ---------------------------------------------------------------- 收藏筛选
    def _on_fav_search(self, _evt=None) -> None:
        self.reload_favorites()

    def _clear_fav_search(self, _evt=None) -> str:
        if self.ent_fav.get():
            self.ent_fav.delete(0, "end")
            self.reload_favorites()
        return "break"

    def _fav_query(self) -> str:
        try:
            return (self.ent_fav.get() or "").strip().lower()
        except Exception:
            return ""

    def _fav_match(self, f) -> bool:
        """分类筛选 + 文本筛选同时生效；文本在 名称 / ID / 大区 / 服务器 / 分类 里找子串。"""
        sel = self._fav_cat_filter()
        if sel and sel != "全部":
            want = "" if sel == favorites.UNSORTED else sel
            if (f.category or "") != want:
                return False
        q = self._fav_query()
        if not q:
            return True
        hay = " ".join((f.item_name or "", str(f.item_id), f.dc or "",
                        f.region or "", getattr(f, "category", "") or "")).lower()
        return q in hay

    # ---------------------------------------------------------------- 分类（v1.2）
    def _fav_cat_filter(self) -> str:
        try:
            return (self.cb_cat.get() or "").strip()
        except Exception:
            return ""

    def _pending_category(self) -> str:
        """新建收藏落在当前筛选的分类里；「全部/未分类」则落未分类。"""
        sel = self._fav_cat_filter()
        if sel and sel not in ("全部", favorites.UNSORTED):
            return sel
        return ""

    def _refresh_cat_values(self) -> None:
        vals = ["全部", favorites.UNSORTED] + favorites.load_categories()
        self.cb_cat["values"] = vals
        if self.cb_cat.get() not in vals:
            self.cb_cat.set("全部")

    def _on_cat_filter(self, _evt=None) -> None:
        self.reload_favorites()

    def _manage_categories(self) -> None:
        """分类管理（非模态）：右边收藏列表照常可选，选中分类后一键指派。

        v1.3：原来用 grab_set() 做模态，导致分类窗打开时收藏列表点不动（一次只能
        干一件事）。现在不抢鼠标，窗口靠面板左侧摆放、保持置顶但不阻塞主界面。
        """
        ui = getattr(self, "_cat_ui", None)
        if ui:
            try:
                if ui["top"].winfo_exists():
                    ui["top"].deiconify()
                    ui["top"].lift()
                    ui["top"].focus_force()
                    return
            except Exception:
                pass
            self._cat_ui = None

        s = self.th.s
        dlg_w, dlg_h = TH.px(524, s), TH.px(580, s)
        top = tk.Toplevel(self.root)
        top.title("收藏分类")
        top.configure(bg=TH.PANEL)
        top.transient(self.root)
        top.columnconfigure(0, weight=1)
        top.rowconfigure(1, weight=1)

        def sync():
            """把「当前选中的收藏」同步到提示文字与按钮标题上。"""
            sel = self.fav_tree.selection()
            name = None
            if sel:
                try:
                    name = self.fav_items[int(sel[0])].item_name
                except (IndexError, ValueError):
                    name = None
            if name:
                lbl_sel.configure(text="待分类：%s" % name, foreground=TH.NQ)
                btn_apply.configure(text="应用到「%s」" % (name if len(name) <= 6 else name[:6] + "…"))
            else:
                lbl_sel.configure(text="待分类：（先在右侧收藏列表点一条）", foreground=TH.WARN)
                btn_apply.configure(text="应用到选中收藏")

        ttk.Label(top, text="分类管理", style="H2.TLabel").grid(
            row=0, column=0, sticky="w", padx=TH.px(14, s), pady=(TH.px(12, s), TH.px(6, s)))

        wrap = ttk.Frame(top, style="Panel.TFrame")
        wrap.grid(row=1, column=0, sticky="nsew", padx=TH.px(14, s))
        wrap.columnconfigure(0, weight=1)
        wrap.rowconfigure(0, weight=1)
        tv = ttk.Treeview(wrap, columns=("cat", "n"), show="headings", selectmode="browse")
        tv.heading("cat", text="分类", anchor="w")
        tv.column("cat", width=TH.px(240, s), anchor="w", stretch=True)
        tv.heading("n", text="数量", anchor="e")
        tv.column("n", width=TH.px(60, s), anchor="e", stretch=False)
        tv.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tv.yview)
        sb.grid(row=0, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)

        def fill():
            tv.delete(*tv.get_children())
            cnt = favorites.counts_by_category()
            order = [favorites.UNSORTED] + favorites.load_categories()
            for name in order:
                if name not in cnt:
                    continue
                tv.insert("", "end", iid=name, values=(name, cnt.get(name, 0)))
            kids = tv.get_children()
            keep = self._fav_cat_filter()
            if keep in kids:
                tv.selection_set(keep)

        fill()

        nrow = ttk.Frame(top, style="Panel.TFrame")
        nrow.grid(row=2, column=0, sticky="ew", padx=TH.px(14, s), pady=(TH.px(10, s), 0))
        nrow.columnconfigure(1, weight=1)
        ttk.Label(nrow, text="新建", style="Dim.TLabel").grid(row=0, column=0, padx=(0, TH.px(6, s)))
        ent = ttk.Entry(nrow, font=self.th.base)
        ent.grid(row=0, column=1, sticky="ew")

        def create(_evt=None):
            name = ent.get().strip()
            r = favorites.add_category(name)
            if r == "ok":
                ent.delete(0, "end")
                self._refresh_cat_values()
                fill()
                tv.selection_set(name)
                self.toast("已新建分类「%s」" % name)
            elif r == "existed":
                self.toast("分类「%s」已存在" % name)
            elif r == "error":
                self.toast("分类写入失败")
            else:
                self.toast("分类名需为 1–%d 个字符，且不能叫「%s」" % (
                    favorites.MAX_CAT_LEN, favorites.UNSORTED))

        ttk.Button(nrow, text="新建", style="TButton", command=create).grid(
            row=0, column=2, padx=(TH.px(6, s), 0))
        ent.bind("<Return>", create)

        midrow = ttk.Frame(top, style="Panel.TFrame")
        midrow.grid(row=3, column=0, sticky="ew", padx=TH.px(14, s), pady=(TH.px(8, s), 0))
        midrow.columnconfigure(0, weight=1)
        lbl_sel = ttk.Label(midrow, text="", style="Dim.TLabel", font=self.th.small)
        lbl_sel.grid(row=0, column=0, sticky="w")

        brow = ttk.Frame(top, style="Panel.TFrame")
        brow.grid(row=4, column=0, sticky="ew", padx=TH.px(14, s), pady=TH.px(10, s))
        brow.columnconfigure(0, weight=1)

        def apply_to_selected(_evt=None):
            cats = tv.selection()
            if not cats:
                self.toast("先在上表选择一个分类")
                return
            name = cats[0]
            sel = self.fav_tree.selection()
            if not sel:
                self.toast("先在右侧收藏列表点一条收藏")
                return
            f = self.fav_items[int(sel[0])]
            if not favorites.set_category(f.key, name):
                self.toast("设置分类失败")
                return
            self.reload_favorites()
            self._refresh_cat_values()
            fill()
            sync()
            self.toast("已把「%s」设为「%s」" % (f.item_name, name))

        def drop():
            cats = tv.selection()
            if not cats:
                self.toast("先在上表选择一个分类")
                return
            name = cats[0]
            if name == favorites.UNSORTED:
                self.toast("「%s」不是可删除的分类" % name)
                return
            if name in favorites.DEFAULT_CATEGORIES:
                self.toast("内置分类不能删除")
                return
            if not messagebox.askyesno(
                    "删除分类",
                    "删除分类「%s」？其下收藏会移到「%s」，收藏本身不删除。" % (
                        name, favorites.UNSORTED), parent=top):
                return
            n = favorites.remove_category(name)
            if n < 0:
                self.toast("删除分类失败")
                return
            self.reload_favorites()
            self._refresh_cat_values()
            fill()
            self.toast("已删除分类「%s」，%d 条收藏移到未分类" % (name, n))

        btn_apply = ttk.Button(brow, text="应用到选中收藏", style="Accent.TButton",
                               command=apply_to_selected)
        btn_apply.grid(row=0, column=1, padx=(0, TH.px(6, s)))
        ttk.Button(brow, text="删除分类", style="Danger.TButton",
                   command=drop).grid(row=0, column=2, padx=(0, TH.px(6, s)))
        ttk.Button(brow, text="关闭", style="TButton",
                   command=top.destroy).grid(row=0, column=3)
        tv.bind("<Double-1>", apply_to_selected)     # 双击分类 = 直接应用

        ttk.Label(top, text="内置分类：" + "、".join(favorites.DEFAULT_CATEGORIES),
                  style="Dim.TLabel", font=self.th.small).grid(
            row=5, column=0, sticky="w", padx=TH.px(14, s), pady=(0, TH.px(6, s)))
        lbl_tip = ttk.Label(top, text="提示：本窗口不阻塞主界面，可先在右侧收藏列表点选物品，再选分类后应用。",
                            style="Dim.TLabel", font=self.th.small)
        lbl_tip.configure(wraplength=TH.px(492, s))
        lbl_tip.grid(row=6, column=0, sticky="w", padx=TH.px(14, s), pady=(0, TH.px(10, s)))

        # 摆在收藏面板左侧，避免盖住要点的列表；放不下就贴住面板左缘
        try:
            px = self.fav_box.winfo_rootx()
            py = self.fav_box.winfo_rooty()
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            x = px - dlg_w - TH.px(12, s)
            if x < 0:
                x = max(0, px - dlg_w + TH.px(48, s))
            y = max(0, min(py - TH.px(40, s), sh - dlg_h - TH.px(40, s)))
            top.geometry("%dx%d+%d+%d" % (dlg_w, dlg_h, x, y))
        except Exception:
            top.geometry("%dx%d" % (dlg_w, dlg_h))

        self._cat_ui = {"top": top, "sync": sync, "fill": fill}

        def on_close():
            self._cat_ui = None
            try:
                top.destroy()
            except Exception:
                pass

        def on_destroy(evt=None):
            # 无论从「关闭」按钮、标题栏 X 还是父窗口销毁，都要把句柄清掉
            if evt is not None and getattr(evt, "widget", None) is not top:
                return
            self._cat_ui = None

        top.bind("<Destroy>", on_destroy, add="+")
        top.protocol("WM_DELETE_WINDOW", on_close)
        sync()
        ent.focus_set()
        # 注意：这里故意不调用 grab_set()，主界面（收藏列表）必须同时可点




    def toggle_fav_panel(self) -> None:
        if self.fav_box.winfo_ismapped():
            self.fav_box.grid_remove()
        else:
            self.fav_box.grid()
            self.reload_favorites()

    def _set_icon(self) -> None:
        """窗口图标取自 data/app.ico（与 exe 内嵌图标同一份），失败则用默认图标。"""
        p = os.path.join(paths.data_dir(), "app.ico")
        if os.path.isfile(p):
            try:
                self.root.iconbitmap(default=p)
            except Exception:
                logging_setup.get("ui").warning("窗口图标加载失败：%s", p)

    def _size_window(self) -> None:
        """按当前屏幕的 90% / 88% 定窗口，居中；不小于逻辑最小尺寸（报告 v1.7 §9.5）。"""
        s = self.th.s
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self._screen = (sw, sh)
        w = max(TH.px(TH.MIN_W, s), min(int(sw * 0.90), sw - 40))
        h = max(TH.px(TH.MIN_H, s), min(int(sh * 0.88), sh - 80))
        w, h = min(w, sw - 20), min(h, sh - 40)
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2 - int(24 * s))
        self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.root.minsize(min(TH.px(TH.MIN_W, s), sw - 20), min(TH.px(TH.MIN_H, s), sh - 40))

    # ---------------------------------------------------- 分辨率变化监听（§9.5）
    def _watch_width(self, evt=None) -> None:
        """窗口宽度变化时决定是否收起左上角大标题（v1.1 自由缩放）。"""
        if evt is not None and evt.widget is not self.root:
            return
        job = getattr(self, "_wjob", None)
        if job:
            try:
                self.root.after_cancel(job)
            except Exception:
                pass
        self._wjob = self.root.after(90, self._fit_title)

    def _fit_title(self) -> None:
        self._wjob = None
        try:
            narrow = self.root.winfo_width() < TH.px(TH.TITLE_MIN_W, self.th.s)
            want = "" if narrow else "FF14universalis物价查询"
            if self.lbl_title.cget("text") != want:
                self.lbl_title.configure(text=want)
        except Exception:
            pass

    def _watch_screen(self, evt=None) -> None:
        if evt is not None and evt.widget is not self.root:
            return
        if self._screen_job:
            try:
                self.root.after_cancel(self._screen_job)
            except Exception:
                pass
        self._screen_job = self.root.after(300, self._check_screen)

    def _check_screen(self) -> None:
        """只在屏幕变小、窗口超出时收缩；不主动放大，避免打断用户调过的尺寸。"""
        self._screen_job = None
        try:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
        except Exception:
            return
        if (sw, sh) == self._screen:
            return
        self._screen = (sw, sh)
        s = self.th.s
        try:
            w, h = self.root.winfo_width(), self.root.winfo_height()
            x, y = self.root.winfo_x(), self.root.winfo_y()
        except Exception:
            return
        if w <= 1 or h <= 1:
            return
        want_w = max(TH.px(TH.MIN_W, s), int(sw * 0.90))
        want_h = max(TH.px(TH.MIN_H, s), int(sh * 0.88))
        nw, nh = min(w, want_w, sw - 20), min(h, want_h, sh - 40)
        nx, ny = min(x, max(0, sw - nw)), min(y, max(0, sh - nh))
        if (nw, nh) != (w, h) or (nx, ny) != (x, y):
            self.root.geometry("%dx%d+%d+%d" % (nw, nh, max(0, nx), max(0, ny)))

    # ------------------------------------------------------------------ 语言
    def _load_langs(self) -> None:
        try:
            langs = lang_sync.load_fallback()
        except Exception:
            langs = []
        if not langs:
            langs = [{"value": "chs", "label": "中文"}]
        self._langs = langs
        self.cb_lang["values"] = [x["label"] for x in langs]
        idx = 0
        for i, x in enumerate(langs):
            if x["value"] == self.cfg.lang:
                idx = i
        self.cb_lang.current(idx)
        self.cfg.lang = langs[idx]["value"]
        self._apply_lang()
        threading.Thread(target=self._sync_langs, daemon=True).start()

    def _sync_langs(self) -> None:
        try:
            st = lang_sync.sync(timeout=8)
        except Exception:
            st = {"source": "fallback", "langs": None, "error": "sync failed"}
        self.root.after(0, self._on_langs_synced, st)

    def _on_langs_synced(self, st) -> None:
        langs = st.get("langs")
        if langs:
            self._langs = langs
            self.cb_lang["values"] = [x["label"] for x in langs]
            cur = self.cfg.lang
            for i, x in enumerate(langs):
                if x["value"] == cur:
                    self.cb_lang.current(i)
                    break
            else:
                self.cb_lang.current(0)
                self.cfg.lang = langs[0]["value"]
                self._apply_lang()
        src = "实时" if st.get("source") == "live" else "内置"
        self.lbl_lang.configure(text="语言列表：%s（%d 项）" % (src, len(self._langs)))

    def _on_lang(self, _evt=None) -> None:
        code = self._langs[self.cb_lang.current()]["value"]
        if code == self.cfg.lang:
            return
        self.cfg.lang = code
        self._apply_lang()
        tab = self.active
        if tab is not None and not tab.busy and not tab.rows and tab.search_text:
            if item_index.search(tab.search_text, 30):
                self.on_query(tab)
                return
        self.toast("物品名语言已切换")

    def _apply_lang(self) -> None:
        item_index.set_lang(self.cfg.lang)
        i18n.set_lang(self.cfg.lang)
        for tab in self.tabs:
            for r in tab.rows:
                nm = item_index.name_of(r.item_id)
                if nm:
                    r.item_name = nm
            v = self.views.get(tab.tab_id)
            if v:
                v.render_rows()
                if tab.selected is not None:
                    v.show_detail(tab.selected)

    # ------------------------------------------------------------------ 标签
    def open_tab(self, region, dc, activate=True) -> TabState:
        if len(self.tabs) >= self.max_tabs:
            self.toast("标签已达上限 %d 个" % self.max_tabs)
            return None
        tab = TabState(tab_id=self._next_id, title="", region=region, dc=dc)
        self._next_id += 1
        self.tabs.append(tab)
        view = TabView(self.nb, self.th, tab, self)
        self.views[tab.tab_id] = view
        self.nb.add(view, text=self._tab_text(tab))
        if activate:
            self.nb.select(view)
            self.active = tab
            self.root.after(60, view.focus_input)
        self._refresh_titles()
        return tab

    def _tab_text(self, tab: TabState) -> str:
        mark = "●" if tab.busy else ("!" if tab.error else ("✓" if tab.rows else ""))
        name = tab.item_name or ("标签 %d" % tab.tab_id)
        return ("%s %s" % (mark, name)).strip()

    def _refresh_titles(self) -> None:
        for tab in self.tabs:
            v = self.views.get(tab.tab_id)
            if v:
                try:
                    self.nb.tab(v, text=self._tab_text(tab))
                except tk.TclError:
                    pass

    def _on_tab_changed(self, _evt=None) -> None:
        cur = self.nb.select()
        for tab in self.tabs:
            v = self.views.get(tab.tab_id)
            if v and str(v) == cur:
                self.active = tab
                tab.view = v
                break

    def _on_new_tab(self) -> None:
        base = self.active
        region = base.region if base else self.cfg.region
        dc = scope_resolver.ALL_DC
        t = self.open_tab(region, dc, activate=True)
        if t:
            self.toast("已新建标签 %d" % t.tab_id)

    def _on_close_tab(self) -> None:
        if self.active:
            self.close_tab(self.active)
        else:
            self.toast("当前没有标签")

    def _on_ctrl_w(self, _evt=None) -> str:
        self._on_close_tab()
        return "break"

    def _on_tab_middle(self, evt) -> str:
        """标签条上中键单击 → 关掉那一个标签。"""
        try:
            idx = self.nb.index("@%d,%d" % (evt.x, evt.y))
        except (tk.TclError, ValueError):
            return "break"
        if idx is None or idx == "":
            return "break"
        try:
            i = int(idx)
        except (TypeError, ValueError):
            return "break"
        if 0 <= i < len(self.tabs):
            self.close_tab(self.tabs[i])
        return "break"

    def close_tab(self, tab: TabState) -> None:
        if tab is None:
            return
        if tab.job:
            tab.job.cancel()
        idx = next((i for i, t in enumerate(self.tabs) if t.tab_id == tab.tab_id), -1)
        v = self.views.pop(tab.tab_id, None)
        if v:
            self.nb.forget(v)
            v.destroy()
        if idx >= 0:
            self.tabs.pop(idx)
        if not self.tabs:
            self.open_tab(self.cfg.region, scope_resolver.ALL_DC, activate=True)
            self.toast("已关闭标签 %d，已开新标签" % tab.tab_id)
            return
        nxt = self.tabs[min(idx, len(self.tabs) - 1)]
        self.active = nxt
        view = self.views.get(nxt.tab_id)
        if view:
            self.nb.select(view)
        self._refresh_titles()
        self.toast("已关闭标签 %d" % tab.tab_id)

    # ------------------------------------------------------------------ 查询
    def on_query(self, tab: TabState) -> None:
        if tab.busy:
            self._cancel_query(tab)
            return
        view = self.views[tab.tab_id]
        raw = (view.ent.get() or "").strip()
        tab.search_text = raw
        if not raw:
            self.toast("请输入物品名称或 ID")
            view.focus_input()
            return
        log = logging_setup.get("ui")
        log.info("query raw=%r lang=%s langs_loaded=%s hits=%d", raw, item_index.current(),
                 item_index.loaded_langs(), len(item_index.search(raw, 30)))
        hits = item_index.search(raw, 30)
        if not hits:
            probe = item_index.probe_langs(raw)
            log.info("probe=%r", probe)
            if probe:
                self._cross_lang_hint(tab, raw, probe)
            else:
                self.toast("未找到匹配物品（当前语言：%s）" % self._lang_label(self.cfg.lang))
                view.focus_input()
            return
        if len(hits) == 1 or (raw.isdigit() and hits[0].item_id == int(raw)):
            self._start_query(tab, hits[0].item_id, hits[0].name)
        else:
            self._pick_item(tab, raw, hits)

    def _lang_label(self, code: str) -> str:
        for x in self._langs:
            if x.get("value") == code:
                return x.get("label") or code
        return code

    def _switch_lang(self, code: str) -> None:
        """切到指定语言并落配置；不重跑查询，由调用方决定。"""
        for i, x in enumerate(self._langs):
            if x.get("value") == code:
                self.cb_lang.current(i)
                break
        self.cfg.lang = code
        self._apply_lang()
        try:
            from .. import config as _cfg
            _cfg.save(self.cfg)
        except Exception:
            pass

    def _cross_lang_hint(self, tab: TabState, raw: str, probe) -> None:
        """当前语言 0 条、别的语言有 → 说明归属并给一键切换（报告 v1.8 §4.1）。"""
        s = self.th.s
        tgt_code, tgt_id, tgt_name = probe[0]
        cur_label = self._lang_label(self.cfg.lang)
        tgt_label = self._lang_label(tgt_code)
        top = tk.Toplevel(self.root)
        top.title("换个语言再搜")
        top.configure(bg=TH.PANEL)
        top.transient(self.root)
        top.resizable(False, False)
        top.geometry("%dx%d" % (TH.px(600, s), TH.px(212, s)))
        top.columnconfigure(0, weight=1)
        ttk.Label(top, text="当前语言「%s」下没有匹配「%s」的物品" % (cur_label, raw),
                  style="H2.TLabel").grid(row=0, column=0, sticky="w",
                                          padx=TH.px(16, s), pady=(TH.px(16, s), TH.px(6, s)))
        ttk.Label(top, text="它看起来是 %s 的物品名：%s（#%d）" % (tgt_label, tgt_name, tgt_id),
                  style="Dim.TLabel").grid(row=1, column=0, sticky="w", padx=TH.px(16, s))
        ttk.Label(top, text="物品 ID 不受语言影响，直接输入 %d 也能查到。" % tgt_id,
                  style="Dim.TLabel").grid(row=2, column=0, sticky="w", padx=TH.px(16, s),
                                           pady=(TH.px(4, s), 0))
        bar = ttk.Frame(top, style="Panel.TFrame")
        bar.grid(row=3, column=0, sticky="e", padx=TH.px(16, s), pady=TH.px(14, s))

        def go():
            top.destroy()
            self._switch_lang(tgt_code)
            tab.search_text = raw
            self.on_query(tab)

        ttk.Button(bar, text="取消", style="TButton", command=top.destroy).grid(row=0, column=0,
                                                                              padx=(0, TH.px(8, s)))
        ttk.Button(bar, text="切到 %s 并搜索" % tgt_label, style="Accent.TButton",
                   command=go).grid(row=0, column=1)
        top.grab_set()

    def _pick_item(self, tab: TabState, raw: str, hits) -> None:
        s = self.th.s
        top = tk.Toplevel(self.root)
        top.title("选择物品")
        top.configure(bg=TH.PANEL)
        top.transient(self.root)
        top.geometry("%dx%d" % (TH.px(520, s), TH.px(460, s)))
        top.columnconfigure(0, weight=1)
        top.rowconfigure(1, weight=1)
        ttk.Label(top, text="“%s” 命中 %d 个物品，选择一项：" % (raw, len(hits)),
                  style="H2.TLabel").grid(row=0, column=0, sticky="w", padx=TH.px(14, s), pady=TH.px(10, s))
        wrap = ttk.Frame(top, style="Panel.TFrame")
        wrap.grid(row=1, column=0, sticky="nsew", padx=TH.px(14, s))
        wrap.columnconfigure(0, weight=1)
        wrap.rowconfigure(0, weight=1)
        tv = ttk.Treeview(wrap, columns=("id", "name", "cat"), show="headings")
        for k, t, w, a in (("id", "ID", 90, "e"), ("name", "名称", 260, "w"), ("cat", "分类", 120, "w")):
            tv.heading(k, text=t, anchor=a)
            tv.column(k, width=TH.px(w, s), anchor=a, stretch=(k == "name"))
        for i, h in enumerate(hits):
            tv.insert("", "end", iid=str(i), values=(h.item_id, h.name, h.category or "—"))
        tv.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tv.yview)
        sb.grid(row=0, column=1, sticky="ns")
        tv.configure(yscrollcommand=sb.set)
        if hits:
            tv.selection_set("0")
            tv.focus("0")

        def take(_evt=None):
            sel = tv.selection()
            if not sel:
                return
            h = hits[int(sel[0])]
            top.destroy()
            self._start_query(tab, h.item_id, h.name)

        tv.bind("<Double-1>", take)
        tv.bind("<Return>", take)
        ttk.Button(top, text="确定查询", style="Accent.TButton", command=take).grid(
            row=2, column=0, sticky="e", padx=TH.px(14, s), pady=TH.px(12, s))
        tv.focus_set()
        top.grab_set()

    def _cancel_query(self, tab: TabState) -> None:
        """点「取消」：立刻复位界面，不等在飞请求。

        旧任务的结果一律按 generation 丢弃（_alive 检查），所以这里可以放心把
        busy 清掉、按钮换回「查询」，用户马上就能再查一次（v1.2 修复）。
        """
        job = tab.job
        if job:
            job.cancel()
        tab.generation += 1          # 旧回调全部失效
        tab.job = None
        tab.busy = False
        v = self.views.get(tab.tab_id)
        if v:
            v.set_busy(False)
            if tab is self.active:
                v.render_rows()      # 保留已到的行，不清空
        self._refresh_titles()
        self.lbl_status.configure(text="已取消", foreground=TH.FG_DIM)

    def _start_query(self, tab: TabState, item_id: int, item_name: str) -> None:
        view = self.views.get(tab.tab_id)
        if not view:
            return
        tab.generation += 1
        tab.item_id = item_id
        tab.item_name = item_name
        tab.rows = []
        tab.selected = 0
        tab.error = None
        job = query_service.make_job(tab.tab_id, tab.generation)
        tab.job = job
        view.tree.delete(*view.tree.get_children())
        view.clear_detail()
        view.set_busy(True)
        self._refresh_titles()
        gen = tab.generation
        scopes = scope_resolver.resolve(tab.region, tab.dc)
        t0 = time.time()
        self.lbl_status.configure(text="查询 %s（%d 个大区）…" % (item_name, len(scopes)),
                                  foreground=TH.ACCENT)

        def worker():
            res = query_service.query_multi(
                scopes, item_id, item_name, job,
                on_row=lambda j, r: self.root.after(0, self._on_row, tab, gen, r),
                on_progress=lambda j, d, t: self.root.after(0, self._on_progress, tab, gen, d, t),
                limiter=self.limiter,
                concurrency=self.cfg.concurrency,
                timeout=self.cfg.timeout,
                listings=self.cfg.listings,
            )
            self.root.after(0, self._on_done, tab, gen, res, t0)

        threading.Thread(target=worker, daemon=True, name="q%d" % tab.tab_id).start()

    def _alive(self, tab: TabState, gen: int) -> bool:
        return tab in self.tabs and tab.generation == gen

    def _on_row(self, tab: TabState, gen: int, row) -> None:
        if not self._alive(tab, gen):
            return
        tab.rows.append(row)
        v = self.views.get(tab.tab_id)
        if not v:
            return
        if tab is self.active:
            v.render_rows()
        self._refresh_titles()

    def _on_progress(self, tab: TabState, gen: int, done: int, total: int) -> None:
        if not self._alive(tab, gen):
            return
        self.lbl_status.configure(text="查询 %s … %d/%d" % (tab.item_name, done, total),
                                  foreground=TH.ACCENT)

    def _on_done(self, tab: TabState, gen: int, res, t0: float) -> None:
        if not self._alive(tab, gen):
            return
        tab.job = None
        tab.busy = False
        v = self.views.get(tab.tab_id)
        if v:
            v.set_busy(False)
            if tab is self.active:
                v.render_rows()
        elapsed = time.time() - t0
        if res.cancelled:
            self.lbl_status.configure(text="已取消", foreground=TH.FG_DIM)
        elif res.errors:
            tab.error = "部分失败"
            self.lbl_status.configure(
                text="完成 %d 个大区，%d 个失败（%s）· %.1fs" % (
                    len(res.rows), len(res.errors), res.errors[0][1], elapsed),
                foreground=TH.ERR)
        else:
            total_list = sum(len(r.nq_detail) + len(r.hq_detail) for r in res.rows)
            note = "（计数为前 50 条内统计）" if any(r.capped for r in res.rows) else ""
            self.lbl_status.configure(
                text="完成 %s · %d 个大区 · %d 条挂单 · %.1fs%s" % (
                    tab.item_name, len(res.rows), total_list, elapsed, note),
                foreground=TH.NQ)
        self._refresh_titles()

    def busy_any(self) -> bool:
        return any(t.busy for t in self.tabs)

    # ------------------------------------------------------------------ 收藏
    def collect_favorites(self, tabs=None):
        out = []
        seen = set()
        skipped = 0
        cat = self._pending_category()
        for tab in (tabs if tabs is not None else [self.active] if self.active else []):
            if not tab.item_id or not tab.item_name:
                skipped += 1
                continue
            f = Favorite(tab.item_id, tab.item_name, tab.region, tab.dc, favorites.now_iso(),
                         category=cat)
            if f.key in seen:
                continue
            seen.add(f.key)
            out.append(f)
        return out, skipped

    def on_favorite(self, tab: TabState) -> None:
        if not tab.item_id:
            self.toast("先查出结果再收藏")
            return
        favs, _ = self.collect_favorites([tab])
        r = favorites.add_many(favs)
        self._report_add(r)
        self.reload_favorites()

    def _on_fav_all(self) -> None:
        favs, skipped = self.collect_favorites(self.tabs)
        if not favs:
            self.toast("没有可收藏的标签（尚未查询）")
            return
        r = favorites.add_many(favs)
        r.skipped_tabs = skipped
        self._report_add(r)
        self.reload_favorites()

    def _report_add(self, r) -> None:
        parts = []
        if r.added:
            parts.append("新增 %d" % r.added)
        if r.existed:
            parts.append("已存在 %d" % r.existed)
        if r.rejected:
            parts.append("超出上限 %d" % r.rejected)
        self.toast("收藏：" + "，".join(parts) if parts else "收藏无变化")

    def reload_favorites(self) -> None:
        # 记住当前选中项，重建列表后尽量恢复，连续分类时不用反复找行
        prev_key = None
        try:
            sel = self.fav_tree.selection()
            if sel:
                prev_key = self.fav_items[int(sel[0])].key
        except (IndexError, ValueError, AttributeError, KeyError):
            prev_key = None
        self.fav_items = favorites.load()
        self._refresh_cat_values()
        self.fav_tree.delete(*self.fav_tree.get_children())
        shown = 0
        for i, f in enumerate(self.fav_items):
            if not self._fav_match(f):
                continue
            # iid 用 fav_items 里的真实下标，过滤后双击/删除仍指向正确条目。
            # 分类/大区前各留一个空格：物品名被列宽裁断时不会和邻列粘在一起。
            self.fav_tree.insert("", "end", iid=str(i), text=f.item_name,
                                 values=(f.item_name,
                                         " " + (f.category or favorites.UNSORTED),
                                         " " + (f.dc or "")))
            shown += 1
        if prev_key is not None:
            for i, f in enumerate(self.fav_items):
                if f.key == prev_key and str(i) in self.fav_tree.get_children():
                    self.fav_tree.selection_set(str(i))
                    break
        total = len(self.fav_items)
        self.lbl_fav_n.configure(
            text=("%d/%d" % (shown, total)) if shown != total else str(total))
        self.fav_shown = shown

    def _remove_fav(self) -> None:
        sel = self.fav_tree.selection()
        if not sel:
            self.toast("先在收藏栏选择一条")
            return
        f = self.fav_items[int(sel[0])]
        if favorites.remove(f.key):
            self.reload_favorites()
            self.toast("已删除收藏")
        else:
            self.toast("删除失败")

    def _clear_favs(self) -> None:
        """清空全部收藏：先确认，再整表重写（v1.1）。"""
        if not self.fav_items:
            self.toast("收藏夹已经是空的")
            return
        if not messagebox.askyesno(
                "清空收藏",
                "确定删除全部 %d 条收藏？此操作不可撤销。" % len(self.fav_items),
                parent=self.root):
            return
        n = favorites.clear_all()
        if n < 0:
            self.toast("清空失败：收藏文件写入被拒绝")
            return
        self.reload_favorites()
        self.toast("已清空 %d 条收藏" % n)

    def _open_fav(self, _evt=None) -> None:
        sel = self.fav_tree.selection()
        if not sel or not self.active:
            return
        f = self.fav_items[int(sel[0])]
        tab = self.active
        if tab.busy:
            self.toast("查询进行中，稍候")
            return
        tab.region = f.region
        tab.dc = f.dc
        v = self.views.get(tab.tab_id)
        if v:
            idx = self._server_index(tab, v)
            v.cb_server.current(idx)
            v._fill_dcs()
            v.ent.delete(0, "end")
            v.ent.insert(0, f.item_name)
            tab.search_text = f.item_name
        self._start_query(tab, f.item_id, f.item_name)

    def _server_index(self, tab, view) -> int:
        try:
            return view._server_raw.index(tab.region)
        except ValueError:
            return 0

    def reload_fav_all(self) -> None:
        self.reload_favorites()

    # ------------------------------------------------------------------ 杂项
    def toast(self, msg: str, ms: int = 2600) -> None:
        self.lbl_status.configure(text=msg, foreground=TH.FG)
        if self._toast_job:
            try:
                self.root.after_cancel(self._toast_job)
            except Exception:
                pass
        self._toast_job = self.root.after(ms, lambda: self.lbl_status.configure(
            text="就绪", foreground=TH.FG_DIM))

    def on_tab_state_changed(self, tab: TabState) -> None:
        self._refresh_titles()
