# -*- coding: utf-8 -*-
"""单个标签页的界面：选择器 + 主表 + NQ/HQ 明细。只负责显示与收集输入。"""
import time
import tkinter as tk
from tkinter import ttk

from .. import i18n, item_index, scope_resolver
from ..models import TabState
from . import theme as TH


def fmt_money(v) -> str:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return "—"
    if n <= 0:
        return "—"
    return "{:,}".format(n)


def fmt_count(v) -> str:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return "—"
    return str(n) if n > 0 else "—"


def _cnt(v) -> str:
    """挂单数：等于 50 表示被请求侧截断，显示下界 50+。"""
    try:
        n = int(v)
    except (TypeError, ValueError):
        return "—"
    if n <= 0:
        return "—"
    if n >= 50:
        return "50+"
    return str(n)


def fmt_age(ms: int) -> str:
    if not ms:
        return "—"
    try:
        ts = float(ms) / 1000.0
    except (TypeError, ValueError):
        return "—"
    diff = time.time() - ts
    if diff < 0:
        diff = 0
    if diff < 60:
        return "刚刚"
    if diff < 3600:
        return "%d 分钟" % (diff // 60)
    if diff < 86400:
        return "%d 小时" % (diff // 3600)
    if diff < 86400 * 7:
        return "%d 天" % (diff // 86400)
    return time.strftime("%m-%d", time.localtime(ts))


def age_tag(ms: int) -> str:
    if not ms:
        return "dead"
    age = time.time() - float(ms) / 1000.0
    if age <= 3600:
        return "fresh"
    if age <= 6 * 3600:
        return "warn"
    if age <= 24 * 3600:
        return "stale"
    return "dead"


MAIN_COLS = [
    ("item", "物品", 200, "w"),
    ("id", "ID", 82, "e"),
    ("dc", "大区", 92, "w"),
    ("nq_min", "NQ 最低", 96, "e"),
    ("hq_min", "HQ 最低", 96, "e"),
    ("nq_cnt", "NQ 挂", 80, "e"),
    ("hq_cnt", "HQ 挂", 80, "e"),
    ("units", "在售*", 88, "e"),
    ("upd", "更新", 96, "e"),
]

DETAIL_COLS = [
    ("price", "单价", 76, "e"),
    ("qty", "数量", 50, "e"),
    ("total", "总价", 86, "e"),
    ("world", "小区", 96, "w"),
    ("wupd", "小区更新", 90, "e"),
    ("retainer", "雇员", 128, "w"),
]


class _Tip:
    """极简 tooltip：鼠标停在指定列上时出现一行说明。"""

    def __init__(self, tree: ttk.Treeview, column: str, text: str, font) -> None:
        self.tree = tree
        self.column = column
        self.text = text
        self.font = font
        self.win = None
        self._after = None
        tree.bind("<Motion>", self._on_motion, add="+")
        tree.bind("<Leave>", self._hide, add="+")

    def _on_motion(self, evt) -> None:
        try:
            col = self.tree.identify_column(evt.x)
        except Exception:
            col = ""
        if col != self.column:
            self._hide()
            return
        if self.win or self._after:
            return
        self._after = self.tree.after(420, lambda: self._show(evt.x_root, evt.y_root))

    def _show(self, x: int, y: int) -> None:
        self._after = None
        win = tk.Toplevel(self.tree)
        win.overrideredirect(True)
        win.configure(bg=TH.BORDER)
        tk.Label(win, text=self.text, font=self.font, bg=TH.PANEL2, fg=TH.FG,
                 padx=8, pady=4).pack(padx=1, pady=1)
        win.geometry("+%d+%d" % (x + 12, y + 18))
        self.win = win

    def _hide(self, _evt=None) -> None:
        if self._after:
            try:
                self.tree.after_cancel(self._after)
            except Exception:
                pass
            self._after = None
        if self.win:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None


class TabView(ttk.Frame):
    def __init__(self, master, th: TH.Theme, tab: TabState, host):
        super().__init__(master, style="Panel.TFrame")
        self.th = th
        self.tab = tab
        self.host = host
        self._detail_rows = {"nq": [], "hq": []}
        self._build()

    # ------------------------------------------------------------------ 构建
    def _build(self) -> None:
        s = self.th.s
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        bar = ttk.Frame(self, style="Panel.TFrame")
        bar.grid(row=0, column=0, sticky="ew", padx=TH.px(12, s), pady=(TH.px(10, s), TH.px(6, s)))
        bar.columnconfigure(5, weight=1, minsize=120)

        ttk.Label(bar, text="服务器", style="Dim.TLabel").grid(row=0, column=0, padx=(0, TH.px(4, s)))
        self.cb_server = ttk.Combobox(bar, state="readonly", width=9, font=self.th.base)
        self.cb_server.grid(row=0, column=1, padx=(0, TH.px(10, s)))

        ttk.Label(bar, text="大区", style="Dim.TLabel").grid(row=0, column=2, padx=(0, TH.px(4, s)))
        self.cb_dc = ttk.Combobox(bar, state="readonly", width=6, font=self.th.base)
        self.cb_dc.grid(row=0, column=3, padx=(0, TH.px(12, s)))

        ttk.Label(bar, text="物品", style="Dim.TLabel").grid(row=0, column=4, padx=(0, TH.px(4, s)))
        self.ent = ttk.Entry(bar, font=self.th.base)
        self.ent.grid(row=0, column=5, sticky="ew")
        self.ent.bind("<Return>", lambda e: self.host.on_query(self.tab))
        self.ent.bind("<KeyRelease>", self._on_key)

        self.btn_query = ttk.Button(bar, text="查询", width=6, style="Accent.TButton",
                                    command=lambda: self.host.on_query(self.tab))
        self.btn_query.grid(row=0, column=6, sticky="e", padx=(TH.px(10, s), TH.px(6, s)))
        self.btn_fav = ttk.Button(bar, text="收藏", width=6, command=lambda: self.host.on_favorite(self.tab))
        self.btn_fav.grid(row=0, column=7)

        # 主表 / 明细：可拖拽分割，默认 3 : 7
        self.paned = ttk.PanedWindow(self, orient="vertical")
        self.paned.grid(row=1, column=0, sticky="nsew",
                        padx=TH.px(12, s), pady=(0, TH.px(12, s)))

        wrap = ttk.Frame(self.paned, style="Panel.TFrame")
        wrap.columnconfigure(0, weight=1)
        wrap.rowconfigure(0, weight=1)
        self.paned.add(wrap, weight=3)
        self.tree = ttk.Treeview(wrap, columns=[c[0] for c in MAIN_COLS], show="headings",
                                 selectmode="browse")
        for key, title, w, anchor in MAIN_COLS:
            self.tree.heading(key, text=title, anchor=anchor)
            self.tree.column(key, width=TH.px(w, s), minwidth=TH.px(w, s), anchor=anchor,
                             stretch=False)
        self.tree.tag_configure("fresh", foreground=TH.FG)
        self.tree.tag_configure("warn", foreground=TH.WARN)
        self.tree.tag_configure("stale", foreground=TH.HQ)
        self.tree.tag_configure("dead", foreground=TH.DEAD)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self._attach_scrollbars(wrap, self.tree)
        self._bind_shift_wheel(self.tree)
        self.tree.bind("<Configure>", self._queue_fit_main, add="+")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        _Tip(self.tree, "#8", "已售出件数含前 50 条以内的统计；表头带 * 表示可能被截断", self.th.small)
        self.tree.bind("<Button-3>", self._on_right_click)
        self.empty = ttk.Label(wrap, text="输入物品名称或 ID 后查询", style="Dim.TLabel",
                               background=TH.PANEL, anchor="center")
        self.empty.grid(row=0, column=0, sticky="nsew")

        # 明细区（标题 + 双栏）
        lower = ttk.Frame(self.paned, style="Panel.TFrame")
        lower.columnconfigure(0, weight=1)
        lower.rowconfigure(1, weight=1)
        self.paned.add(lower, weight=7)

        head = ttk.Frame(lower, style="Panel.TFrame")
        head.grid(row=0, column=0, sticky="ew", pady=(TH.px(8, s), 0))
        head.columnconfigure(1, weight=1)
        self.lbl_detail = ttk.Label(head, text="挂单明细", style="H2.TLabel")
        self.lbl_detail.grid(row=0, column=0, sticky="w")
        self.lbl_hint = ttk.Label(head, text="", style="Dim.TLabel")
        self.lbl_hint.grid(row=0, column=1, sticky="e")

        panes = ttk.PanedWindow(lower, orient="horizontal")
        panes.grid(row=1, column=0, sticky="nsew", pady=(TH.px(4, s), 0))
        self.panes_h = panes
        self.tree_nq = self._make_detail(panes, 0, "NQ · 普通品质", TH.NQ, "nq")
        self.tree_hq = self._make_detail(panes, 1, "HQ · 高品质", TH.HQ, "hq")

        self._fill_servers()
        self.after(80, self._init_sash)
        self.after(140, self._init_hsash)

    def _fit_main(self) -> None:
        """行数变化后把主表压到刚好够显示（不铺满 3 成空白）。"""
        try:
            n = len(self.tab.rows)
            total = self.paned.winfo_height()
            if n <= 0 or total < 300:
                return
            want = self.th.row_h * (n + 1) + TH.px(10, self.th.s)
            if want < total * 0.62:
                self.paned.sashpos(0, int(want))
        except Exception:
            pass

    def _init_sash(self) -> None:
        """默认把分割线放在 30% 处（主表 3 : 明细 7）。"""
        try:
            h = self.paned.winfo_height()
            if h > 200:
                self.paned.sashpos(0, int(h * 0.3))
        except Exception:
            pass

    def _init_hsash(self) -> None:
        """明细双栏默认 50 : 50，用户可左右拖拽（v1.1）。"""
        try:
            w = self.panes_h.winfo_width()
            if w > 200:
                self.panes_h.sashpos(0, int(w * 0.5))
        except Exception:
            pass

    def _attach_scrollbars(self, parent: ttk.Frame, tv: ttk.Treeview) -> None:
        """四格布局：表 / 纵条 / 横条 / 右下角占位。列宽固定，窄了就横向滚。"""
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        vsb = ttk.Scrollbar(parent, orient="vertical", command=tv.yview)
        vsb.grid(row=0, column=1, sticky="ns")
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=tv.xview)
        hsb.grid(row=1, column=0, sticky="ew")
        corner = ttk.Frame(parent, style="Panel.TFrame")
        corner.grid(row=1, column=1, sticky="nsew")
        tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

    def _bind_shift_wheel(self, tv: ttk.Treeview) -> None:
        """Shift + 滚轮 → 横向滚动；普通滚轮维持 Tk 默认纵向。"""
        def on_wheel(evt):
            if evt.state & 0x0001:
                step = int(-1 * (evt.delta / 120)) if evt.delta else 0
                tv.xview_scroll(step, "units")
                return "break"
            return None
        tv.bind("<MouseWheel>", on_wheel, add="+")

    def _queue_fit_main(self, _evt=None) -> None:
        job = getattr(self, "_fitw_job", None)
        if job:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._fitw_job = self.after(120, self._resize_main)

    def _resize_main(self) -> None:
        """宽了均分余量；略窄按比例压缩保证看得全；再窄就保持固定宽度，交给横向滚动条。"""
        self._fitw_job = None
        self._apply_widths(self.tree, MAIN_COLS)

    def _apply_widths(self, tv: ttk.Treeview, cols) -> None:
        s = self.th.s
        avail = tv.winfo_width() - TH.px(4, s)
        if avail <= 1:
            return
        base = dict((k, TH.px(w, s)) for k, _t, w, _a in cols)
        total = sum(base.values())
        if avail >= total:
            extra = avail - total
            each = extra // len(cols)
            left = extra - each * len(cols)
            for i, (k, _t, _w, _a) in enumerate(cols):
                tv.column(k, width=base[k] + each + (1 if i < left else 0))
            return
        ratio = float(avail) / float(total)
        if ratio >= 0.75:
            widths = dict((k, int(base[k] * ratio)) for k in base)
            short = avail - sum(widths.values())
            if short > 0:
                widths[cols[0][0]] += short
            for k, v in widths.items():
                tv.column(k, width=max(TH.px(48, s), v))
            return
        for k, v in base.items():
            tv.column(k, width=v)

    def _queue_fit_detail(self, tv) -> None:
        jobs = getattr(self, "_fitd_jobs", None)
        if jobs is None:
            jobs = {}
            self._fitd_jobs = jobs
        job = jobs.get(id(tv))
        if job:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        jobs[id(tv)] = self.after(120, lambda: self._resize_detail(tv))

    def _resize_detail(self, tv) -> None:
        jobs = getattr(self, "_fitd_jobs", None) or {}
        jobs[id(tv)] = None
        self._apply_widths(tv, DETAIL_COLS)

    def _make_detail(self, parent, col, title, color, key) -> ttk.Treeview:
        s = self.th.s
        gap = TH.px(6, s)
        # 左栏右侧留 gap、右栏左侧留 gap：PanedWindow 的窗格本身不支持 padding
        box = ttk.Frame(parent, style="Panel.TFrame",
                        padding=(0, 0, gap, 0) if col == 0 else (gap, 0, 0, 0))
        if isinstance(parent, ttk.PanedWindow):
            parent.add(box, weight=1)
        else:
            box.grid(row=0, column=col, sticky="nsew",
                     padx=(0, gap) if col == 0 else (gap, 0))
        box.columnconfigure(0, weight=1)
        box.rowconfigure(1, weight=1)
        lab = ttk.Label(box, text=title, background=TH.PANEL, foreground=color,
                        font=self.th.bold)
        lab.grid(row=0, column=0, sticky="w", pady=(0, TH.px(4, s)))
        tw = ttk.Frame(box, style="Panel.TFrame")
        tw.grid(row=1, column=0, sticky="nsew")
        tw.columnconfigure(0, weight=1)
        tw.rowconfigure(0, weight=1)
        tv = ttk.Treeview(tw, columns=[c[0] for c in DETAIL_COLS], show="headings",
                          selectmode="browse", height=3)
        for k, t, w, a in DETAIL_COLS:
            tv.heading(k, text=t, anchor=a)
            tv.column(k, width=TH.px(w, s), minwidth=TH.px(w, s), anchor=a, stretch=False)
        tv.tag_configure("alt", background=TH.ROW_ALT)
        tv.tag_configure("fresh", foreground=TH.FG)
        tv.tag_configure("warn", foreground=TH.WARN)
        tv.tag_configure("stale", foreground=TH.HQ)
        tv.tag_configure("dead", foreground=TH.DEAD)
        tv.grid(row=0, column=0, sticky="nsew")
        self._attach_scrollbars(tw, tv)
        self._bind_shift_wheel(tv)
        tv.bind("<Configure>", lambda e, w=tv: self._queue_fit_detail(w), add="+")
        return tv

    # ------------------------------------------------------------------ 选择器
    def _fill_servers(self) -> None:
        servers = scope_resolver.servers()
        self._server_raw = [sv.raw for sv in servers]
        self.cb_server["values"] = ["%s · %d区" % (sv.display, sv.dc_count) for sv in servers]
        idx = self._server_raw.index(self.tab.region) if self.tab.region in self._server_raw else 0
        self.cb_server.current(idx)
        self.cb_server.bind("<<ComboboxSelected>>", self._on_server)
        self._fill_dcs()

    def _fill_dcs(self) -> None:
        names = [scope_resolver.ALL_DC] + scope_resolver.dc_names(self.tab.region)
        self._dc_names = names
        self.cb_dc["values"] = names
        idx = names.index(self.tab.dc) if self.tab.dc in names else 0
        self.cb_dc.current(idx)
        self.tab.dc = names[idx]
        self.cb_dc.bind("<<ComboboxSelected>>", self._on_dc)
        self._sync_query_state()

    def _on_server(self, _evt=None) -> None:
        if self.host.busy_any():
            self.cb_server.current(self._server_raw.index(self.tab.region)
                                   if self.tab.region in self._server_raw else 0)
            self.host.toast("有查询正在进行，稍候再切换服务器")
            return
        raw = self._server_raw[self.cb_server.current()]
        if raw == self.tab.region:
            return
        self.tab.region = raw
        self.tab.dc = scope_resolver.ALL_DC
        self._fill_dcs()
        self.tab.rows = []
        self.render_rows()
        self.clear_detail()
        self.host.on_tab_state_changed(self.tab)

    def _on_dc(self, _evt=None) -> None:
        if self.host.busy_any():
            self.cb_dc.current(self._dc_names.index(self.tab.dc))
            self.host.toast("有查询正在进行，稍候再切换大区")
            return
        self.tab.dc = self._dc_names[self.cb_dc.current()]
        self.host.on_tab_state_changed(self.tab)

    def _on_key(self, _evt=None) -> None:
        self.tab.search_text = self.ent.get()

    def _sync_query_state(self) -> None:
        ok = bool(self.tab.region) and bool(self.cb_dc["values"])
        self.btn_query.state(["!disabled"] if ok and not self.tab.busy else ["disabled"])

    # ------------------------------------------------------------------ 渲染
    def set_busy(self, busy: bool) -> None:
        self.tab.busy = busy
        self._sync_query_state()
        if busy:
            self.btn_query.configure(text="取消")
            self.btn_query.state(["!disabled"])
            self.btn_query.configure(style="TButton")
        else:
            self.btn_query.configure(text="查询")
            self.btn_query.state(["!disabled"])
            self.btn_query.configure(style="Accent.TButton")

    def render_rows(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self.tree.xview_moveto(0)
        self.tree.yview_moveto(0)
        rows = self.tab.rows
        if not rows:
            self.empty.lift()
            return
        self.empty.lower()
        for i, r in enumerate(rows):
            tag = age_tag(r.last_upload_ms)
            self.tree.insert("", "end", iid=str(i), tags=(tag,), values=(
                r.item_name, "#%d" % r.item_id, r.dc,
                fmt_money(r.nq_min), fmt_money(r.hq_min),
                _cnt(r.nq_listings), _cnt(r.hq_listings),
                fmt_count(r.nq_units + r.hq_units),
                fmt_age(r.last_upload_ms),
            ))
        if len(rows) != getattr(self, "_fitted_n", -1):
            self._fitted_n = len(rows)
            self.after(30, self._fit_main)
        if self.tab.selected is not None and self.tab.selected < len(rows):
            iid = str(self.tab.selected)
            self.tree.selection_set(iid)
            self.tree.see(iid)
        else:
            self.tree.selection_set(str(0))
            self.tab.selected = 0
            self.show_detail(0)

    def _on_right_click(self, evt) -> None:
        iid = self.tree.identify_row(evt.y)
        if not iid:
            return
        try:
            idx = int(iid)
            row = self.tab.rows[idx]
        except (ValueError, IndexError):
            return
        self.tree.selection_set(iid)
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="复制物品 ID（%d）" % row.item_id,
                      command=lambda: self._copy_id(row.item_id))
        m.add_command(label="复制物品名", command=lambda: self._copy_text(row.item_name))
        try:
            m.tk_popup(evt.x_root, evt.y_root)
        finally:
            m.grab_release()

    def _copy_id(self, item_id: int) -> None:
        self.clipboard_clear()
        self.clipboard_append(str(item_id))
        self.host.toast("已复制 ID %d" % item_id)

    def _copy_text(self, text: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(text)
        self.host.toast("已复制「%s」" % text)

    def _on_select(self, _evt=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        self.tab.selected = idx
        self.show_detail(idx)

    def show_detail(self, idx: int) -> None:
        if idx is None or idx >= len(self.tab.rows):
            self.clear_detail()
            return
        row = self.tab.rows[idx]
        self.lbl_detail.configure(text="%s · #%d · %s 挂单明细" % (row.item_name, row.item_id, row.dc))
        self.lbl_hint.configure(text="大区最新 " + fmt_age(row.last_upload_ms))
        self._fill_detail(self.tree_nq, row.nq_detail, row.world_times)
        self._fill_detail(self.tree_hq, row.hq_detail, row.world_times)

    def _fill_detail(self, tv: ttk.Treeview, items, world_times=None) -> None:
        tv.delete(*tv.get_children())
        tv.xview_moveto(0)
        tv.yview_moveto(0)
        wt = world_times or {}
        for i, l in enumerate(items[:50]):
            ms = wt.get(getattr(l, "world_id", 0)) or 0
            tags = []
            if i % 2:
                tags.append("alt")
            if ms:
                tags.append(age_tag(ms))
            tv.insert("", "end", tags=tuple(tags), values=(
                fmt_money(l.price), l.quantity,
                fmt_money(l.total or l.price * l.quantity),
                l.world or "—",
                fmt_age(ms) if ms else "—",
                l.retainer or "—",
            ))

    def clear_detail(self) -> None:
        self.lbl_detail.configure(text="挂单明细")
        self.lbl_hint.configure(text="")
        self.tree_nq.delete(*self.tree_nq.get_children())
        self.tree_hq.delete(*self.tree_hq.get_children())

    def focus_input(self) -> None:
        self.ent.focus_set()
        self.ent.select_range(0, "end")
