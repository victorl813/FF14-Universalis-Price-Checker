# -*- coding: utf-8 -*-
"""纯数据结构，不含逻辑、不 import 任何业务模块。"""
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Server:
    raw: str          # 接口原值，如 "中国" / "한국"
    display: str      # 展示名，如 "国服"
    dc_count: int


@dataclass(frozen=True)
class DcInfo:
    name: str
    world_count: int


@dataclass(frozen=True)
class ItemInfo:
    item_id: int
    name: str
    category: str = ""


@dataclass
class Listing:
    price: int
    quantity: int
    total: int
    tax: int
    hq: bool
    world: str
    retainer: str
    city: str
    reviewed_at: int      # 秒
    is_crafted: bool = False
    world_id: int = 0


@dataclass
class Sale:
    price: int
    quantity: int
    hq: bool
    sold_at: int          # 秒


@dataclass
class ItemQuote:
    item_id: int
    dc: str
    hq: bool
    min_price: int = 0
    avg_price: int = 0
    current_avg: int = 0
    max_price: int = 0
    listings_count: int = 0
    units_for_sale: int = 0
    avg_sale_velocity: float = 0.0
    units_sold: int = 0
    last_upload_ms: int = 0
    listings: list = field(default_factory=list)
    world_times: dict = field(default_factory=dict)
    has_data: bool = False
    error: str = ""


@dataclass
class DcQuote:
    """一个大区的完整报价：NQ 与 HQ 各一次请求后合并。"""
    dc: str
    nq: ItemQuote | None = None
    hq: ItemQuote | None = None
    error: str = ""


@dataclass
class Row:
    """主表一行：一个物品在一个大区（NQ/HQ 分列）。"""
    item_id: int
    item_name: str
    dc: str
    nq_min: int = 0
    hq_min: int = 0
    nq_listings: int = 0
    hq_listings: int = 0
    nq_units: int = 0
    hq_units: int = 0
    nq_velocity: float = 0.0
    hq_velocity: float = 0.0
    last_upload_ms: int = 0
    stale: bool = False
    nq_detail: list = field(default_factory=list)
    hq_detail: list = field(default_factory=list)
    world_times: dict = field(default_factory=dict)
    capped: bool = False


@dataclass
class Favorite:
    item_id: int
    item_name: str
    region: str
    dc: str
    created_at: str = ""
    # 自定义分类：空串表示「未分类」（旧版 favorites.json 没有该字段，按空串迁移）
    category: str = ""

    @property
    def key(self):
        return (self.item_id, self.region, self.dc)


@dataclass
class AddManyResult:
    added: int = 0
    existed: int = 0
    rejected: int = 0
    skipped_tabs: int = 0


@dataclass
class TabState:
    tab_id: int
    title: str = ""
    region: str | None = None
    dc: str = "全部"
    search_text: str = ""
    rows: list = field(default_factory=list)
    selected: int | None = None
    scroll_pos: float = 0.0
    detail_open: bool = False
    generation: int = 0
    busy: bool = False
    error: str = ""
    item_id: int = 0
    item_name: str = ""
    # 查询任务句柄：从未查询过的标签也必须可读，否则关闭/退出时会 AttributeError
    job: object = None


@dataclass
class BatchResult:
    rows: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    cancelled: bool = False
