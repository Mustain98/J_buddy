"""Suggestions feed: paginated reads over the Redis pool, with a synchronous cold build so
the feed is never empty while scored jobs exist in Postgres, and an explicit refresh
endpoint that re-collects the user's queries when every page has been traversed.
"""

import asyncio
import math

from arq.connections import ArqRedis
from fastapi import APIRouter, Depends, HTTPException, Query

from app.suggestions.pool import (
    DEFAULT_PAGE_SIZE,
    cache_payloads,
    pool_exists,
    read_page,
    write_pool,
)
from app.suggestions.schemas import SuggestionBatch, SuggestionItem
from app.suggestions.service import build_pool_rows, payloads_from_db
from app.task_manager.deps import get_arq
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

router = APIRouter(prefix="/suggestions", tags=["suggestions"])


@router.get("", response_model=SuggestionBatch)
async def get_suggestions(
    page: int = Query(1, ge=1),
    count: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    arq: ArqRedis = Depends(get_arq),
):
    uid = str(current_user.id)

    # Cold / invalidated pool: build synchronously from the DB — the feed must not come
    # back empty while scored jobs exist in Postgres.
    if not await pool_exists(arq, uid):
        try:
            rows = await asyncio.to_thread(build_pool_rows, uid)
        except HTTPException:
            return SuggestionBatch(status="no_cv", page=page)
        if not rows:
            # Genuinely nothing to score yet — kick off a recollect (fetch the user's
            # queries from the provider) and tell the client to retry.
            await arq.enqueue_job("refill_suggestion_pool", uid, _job_id=f"refill:{uid}")
            return SuggestionBatch(status="building", page=page)
        await write_pool(arq, uid, rows)

    items, missing, total = await read_page(arq, uid, page, count)

    # A shared job:{id} payload can outlive its TTL independently of this user's pool —
    # hydrate the gaps from Postgres and re-cache instead of dropping suggestions.
    if missing:
        hydrated = await asyncio.to_thread(payloads_from_db, missing)
        await cache_payloads(arq, hydrated)
        items = [
            {**it, "job": hydrated[it["job_id"]]} if it["job"] is None and it["job_id"] in hydrated
            else it
            for it in items
        ]
        # A job evicted from the DB can't be served — drop its placeholder.
        items = [it for it in items if it["job"] is not None]

    return SuggestionBatch(
        status="ok",
        page=page,
        count=len(items),
        total=total,
        total_pages=math.ceil(total / count) if total else 0,
        has_next=page * count < total,
        jobs=[SuggestionItem(**it) for it in items],
    )


@router.post("/refresh", response_model=SuggestionBatch)
async def refresh_suggestions(
    current_user: User = Depends(get_current_user),
    arq: ArqRedis = Depends(get_arq),
):
    """Re-enqueue the user's queries (fresh provider fetch) and rebuild the pool. The old
    pool keeps serving until the worker's rebuild overwrites it, so there is no gap; call
    this when every page has been traversed (``has_next`` false)."""
    uid = str(current_user.id)
    await arq.enqueue_job("refill_suggestion_pool", uid, _job_id=f"refill:{uid}")
    return SuggestionBatch(status="refreshing")
