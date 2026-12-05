# -*- coding: utf-8 -*-
"""Universalis v2 端点语义：只负责 URL 构造与响应到 models 的映射。"""
import urllib.parse

from . import http_client
from .models import ItemQuote, Listing, Sale

BASE = "https://universalis.app/api/v2"


def _dc(dc: str) -> str:
    return urllib.parse.quote(dc, safe="")


def fetch_dcs(timeout=20, limiter=None, cancel=None):
    data = http_client.get_json(BASE + "/data-centers", timeout=timeout, limiter=limiter, cancel=cancel)
    return data if isinstance(data, list) else []


def fetch_worlds(timeout=20, limiter=None, cancel=None):
    data = http_client.get_json(BASE + "/worlds", timeout=timeout, limiter=limiter, cancel=cancel)
    return data if isinstance(data, list) else []


def fetch_marketable(timeout=30, limiter=None, cancel=None):
    data = http_client.get_json(BASE + "/marketable", timeout=timeout, limiter=limiter, cancel=cancel)
    return set(int(x) for x in data) if isinstance(data, list) else set()


def fetch_quote(dc: str, item_id: int, hq: bool, listings: int = None, entries: int = 0,
                timeout=20, limiter=None, cancel=None) -> ItemQuote:
    """listings=None 时拉全量（计数与在售量才准确）；传 N 会同时截断 listingsCount。"""
    params = {"entries": int(entries), "hq": "1" if hq else "0"}
    if listings is not None:
        params["listings"] = int(listings)
    url = "%s/%s/%d" % (BASE, _dc(dc), int(item_id))
    data = http_client.get_json(url, params=params, timeout=timeout, limiter=limiter, cancel=cancel)
    return _parse_quote(item_id, dc, hq, data)


def _parse_quote(item_id: int, dc: str, hq: bool, d: dict) -> ItemQuote:
    q = ItemQuote(item_id=item_id, dc=str(d.get("dcName") or dc), hq=hq)
    q.has_data = bool(d.get("hasData"))
    q.min_price = int(d.get("minPrice") or 0)
    q.max_price = int(d.get("maxPrice") or 0)
    q.avg_price = int(d.get("averagePrice") or 0)
    q.current_avg = int(d.get("currentAveragePrice") or 0)
    q.listings_count = int(d.get("listingsCount") or 0)
    q.units_for_sale = int(d.get("unitsForSale") or 0)
    q.units_sold = int(d.get("unitsSold") or 0)
    q.avg_sale_velocity = float(d.get("hqSaleVelocity" if hq else "nqSaleVelocity") or 0.0)
    q.last_upload_ms = int(d.get("lastUploadTime") or 0)
    for x in (d.get("listings") or []):
        try:
            price = int(x.get("pricePerUnit") or 0)
            qty = int(x.get("quantity") or 0)
            q.listings.append(Listing(
                price=price,
                quantity=qty,
                total=int(x.get("total") or (price * qty)),
                tax=int(x.get("tax") or 0),
                hq=bool(x.get("hq")),
                world=str(x.get("worldName") or ""),
                world_id=int(x.get("worldID") or 0),
                retainer=str(x.get("retainerName") or ""),
                city=str(x.get("retainerCity") or ""),
                reviewed_at=int(x.get("lastReviewTime") or 0),
                is_crafted=bool(x.get("isCrafted")),
            ))
        except (TypeError, ValueError):
            continue
    for k, v in (d.get("worldUploadTimes") or {}).items():
        try:
            q.world_times[int(k)] = int(v)
        except (TypeError, ValueError):
            continue
    # 接口的 minPrice 在该品质无挂单时会回退成另一品质的值，因此以挂单明细为准。
    prices = [l.price for l in q.listings if l.price > 0 and l.quantity > 0]
    q.min_price = min(prices) if prices else 0
    return q


def fetch_history(dc: str, item_id: int, entries: int = 20, hq=None,
                  timeout=20, limiter=None, cancel=None):
    params = {"entries": int(entries)}
    if hq is not None:
        params["hq"] = "1" if hq else "0"
    url = "%s/history/%s/%d" % (BASE, _dc(dc), int(item_id))
    data = http_client.get_json(url, params=params, timeout=timeout, limiter=limiter, cancel=cancel)
    out = []
    for x in (data.get("entries") or []):
        try:
            out.append(Sale(price=int(x.get("pricePerUnit") or 0),
                            quantity=int(x.get("quantity") or 0),
                            hq=bool(x.get("hq")),
                            sold_at=int(x.get("timestamp") or 0)))
        except (TypeError, ValueError):
            continue
    return out
