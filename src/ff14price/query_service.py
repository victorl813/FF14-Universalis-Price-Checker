# -*- coding: utf-8 -*-
"""多 DC 查询编排：全局并发、限流、进度、取消、单 DC 失败不拖垮整体。"""
import threading
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field

from . import api_universalis, http_client
from .models import BatchResult, Row


@dataclass
class QueryJob:
    tab_id: int
    generation: int
    created: float = 0.0
    _ev: threading.Event = field(default_factory=threading.Event)

    def cancel(self) -> None:
        self._ev.set()

    def cancelled(self) -> bool:
        return self._ev.is_set()


def make_job(tab_id: int, generation: int) -> QueryJob:
    return QueryJob(tab_id=tab_id, generation=generation)


def _fetch_dc(dc: str, item_id: int, job: QueryJob, timeout: float,
              limiter, listings: int):
    nq = api_universalis.fetch_quote(dc, item_id, hq=False, listings=listings,
                                     timeout=timeout, limiter=limiter, cancel=job.cancelled)
    if job.cancelled():                       # NQ 回来后先看要不要继续要 HQ
        raise http_client.HttpError("cancelled")
    hq = api_universalis.fetch_quote(dc, item_id, hq=True, listings=listings,
                                     timeout=timeout, limiter=limiter, cancel=job.cancelled)
    return nq, hq


def build_row(item_id: int, item_name: str, dc: str, nq, hq) -> Row:
    return Row(
        item_id=item_id, item_name=item_name, dc=dc,
        nq_min=nq.min_price if nq else 0,
        hq_min=hq.min_price if hq else 0,
        nq_listings=nq.listings_count if nq else 0,
        hq_listings=hq.listings_count if hq else 0,
        nq_units=nq.units_for_sale if nq else 0,
        hq_units=hq.units_for_sale if hq else 0,
        nq_velocity=nq.avg_sale_velocity if nq else 0.0,
        hq_velocity=hq.avg_sale_velocity if hq else 0.0,
        last_upload_ms=max(nq.last_upload_ms if nq else 0, hq.last_upload_ms if hq else 0),
        nq_detail=list(nq.listings) if nq else [],
        hq_detail=list(hq.listings) if hq else [],
        world_times=dict((nq.world_times if nq else None) or (hq.world_times if hq else None) or {}),
        capped=bool((nq and nq.listings_count >= 50) or (hq and hq.listings_count >= 50)),
    )


def query_multi(scopes, item_id: int, item_name: str, job: QueryJob,
                on_row=None, on_progress=None,
                limiter: http_client.RateLimiter = None,
                concurrency: int = 3, timeout: float = 20, listings: int = 50) -> BatchResult:
    """对每个 DC 各取 NQ/HQ 两次，合并成一行回调。全部在调用线程的池内完成。

    取消语义（v1.2）：一旦 job 被取消，立即返回，**不等在飞请求**。
    在飞请求由 http_client 的分块读取与限流器内的取消轮询自行退出（百毫秒级），
    这样界面能立刻把「取消」换回「查询」。
    """
    res = BatchResult()
    total = len(scopes)
    if not scopes:
        return res
    done = 0
    workers = max(1, min(int(concurrency), 5, total))
    pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="q%d" % job.tab_id)
    futures = []
    try:
        futures = [(pool.submit(_fetch_dc, dc, item_id, job, timeout, limiter, listings), dc)
                   for dc in scopes]
        for fut, dc in futures:
            try:
                # 轮询式等待：即使底层请求一刻不停，取消也能在 ~100ms 内脱身
                while True:
                    if job.cancelled():
                        res.cancelled = True
                        break
                    try:
                        nq, hq = fut.result(timeout=0.1)
                        break
                    except FutureTimeout:
                        continue
                if res.cancelled:
                    break
                row = build_row(item_id, item_name, dc, nq, hq)
                res.rows.append(row)
                if on_row:
                    on_row(job, row)
            except http_client.HttpError as e:
                if e.kind == "cancelled":
                    res.cancelled = True
                    break
                res.errors.append((dc, e.kind, e.status))
            except Exception as e:  # 保护单 DC 异常不拖垮整体
                res.errors.append((dc, "unexpected", str(e)[:80]))
            done += 1
            if on_progress:
                on_progress(job, done, total)
    finally:
        # wait=False：取消时立刻放手，未开始的 future 直接丢弃
        pool.shutdown(wait=False, cancel_futures=True)
    res.cancelled = res.cancelled or job.cancelled()
    return res
