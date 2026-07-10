"""Redis operations for the per-user suggestion pool.

Layout (all keys expire after ``TTL_SECONDS``):
- ``pool:{uid}``    ZSET  member=job_id score=fit
- ``meta:{uid}``    HASH  job_id -> {"fit","reason","matched"}
- ``job:{id}``      STR   JSON payload, shared across all users

Reads are **paginated and non-destructive**: ``read_page`` slices the ZSET by rank and
never removes members. The pool is replaced wholesale (``write_pool``) on rebuild and
dropped (``invalidate_pool``) when the CV/query set changes; the explicit
``POST /suggestions/refresh`` endpoint re-collects jobs and rebuilds.

The client is arq's pool (``ArqRedis`` is a ``redis.asyncio.Redis``); responses are bytes.
"""

import json

from redis.asyncio import Redis

TTL_SECONDS = 3 * 24 * 60 * 60  # 3 days
DEFAULT_PAGE_SIZE = 10


def _pool(uid: str) -> str: return f"pool:{uid}"
def _meta(uid: str) -> str: return f"meta:{uid}"
def _job(job_id: str) -> str: return f"job:{job_id}"


async def pool_exists(redis: Redis, user_id: str) -> bool:
    return bool(await redis.exists(_pool(user_id)))


async def invalidate_pool(redis: Redis, user_id: str) -> None:
    """Drop the per-user pool so it rebuilds on next read. Shared job payloads are left.
    (Also deletes the legacy ``served:{uid}`` key from the old sliding-window design.)"""
    await redis.delete(_pool(user_id), _meta(user_id), f"served:{user_id}")


async def write_pool(redis: Redis, user_id: str, rows: list[dict]) -> int:
    """Replace the user's ranked pool."""
    await redis.delete(_pool(user_id), _meta(user_id))
    if not rows:
        return 0

    pipe = redis.pipeline(transaction=False)
    scores = {r["job_id"]: r["fit"] for r in rows}
    meta = {
        r["job_id"]: json.dumps({"fit": r["fit"], "reason": r["reason"], "matched": r["matched"]})
        for r in rows
    }
    pipe.zadd(_pool(user_id), scores)
    pipe.hset(_meta(user_id), mapping=meta)
    for r in rows:
        pipe.set(_job(r["job_id"]), json.dumps(r["payload"]), ex=TTL_SECONDS)
    pipe.expire(_pool(user_id), TTL_SECONDS)
    pipe.expire(_meta(user_id), TTL_SECONDS)
    await pipe.execute()
    return len(rows)


async def cached_item(redis: Redis, user_id: str, job_id: str) -> dict | None:
    """One job with its cached fit/reason, or None when either half has expired.

    Safe to serve: the meta hash is dropped whenever the CV or query set changes,
    so a hit is always consistent with the user's current profile.
    """
    meta = await redis.hget(_meta(user_id), job_id)
    payload = await redis.get(_job(job_id))
    if meta is None or payload is None:
        return None
    info = json.loads(meta)
    return {
        "job_id": job_id,
        "fit": info.get("fit"),
        "reason": info.get("reason"),
        "matched": info.get("matched", []),
        "job": json.loads(payload),
    }


async def read_page(
    redis: Redis, user_id: str, page: int, size: int
) -> tuple[list[dict], list[str], int]:
    """One page of the ranked pool, best fit first — non-destructive.

    Returns ``(items, missing_ids, total)``. Items whose shared ``job:{id}`` payload has
    expired come back in ``missing_ids`` (in rank order) with a placeholder in ``items``
    (``job=None``); the caller hydrates them from the DB and re-caches. ``total`` is the
    pool size, for total_pages/has_next.
    """
    start = (page - 1) * size
    ranked = await redis.zrevrange(_pool(user_id), start, start + size - 1)
    total = int(await redis.zcard(_pool(user_id)))
    if not ranked:
        return [], [], total

    ids = [(m.decode() if isinstance(m, bytes) else m) for m in ranked]
    payloads = await redis.mget([_job(i) for i in ids])
    metas = await redis.hmget(_meta(user_id), ids)

    items: list[dict] = []
    missing: list[str] = []
    for job_id, payload, meta in zip(ids, payloads, metas):
        info = json.loads(meta) if meta else {}
        if payload is None:
            missing.append(job_id)
        items.append({
            "job_id": job_id,
            "fit": info.get("fit"),
            "reason": info.get("reason"),
            "matched": info.get("matched", []),
            "job": json.loads(payload) if payload is not None else None,
        })
    return items, missing, total


async def cache_payloads(redis: Redis, payloads: dict[str, dict]) -> None:
    """Re-cache shared job payloads (after hydrating expired ones from the DB)."""
    if not payloads:
        return
    pipe = redis.pipeline(transaction=False)
    for job_id, payload in payloads.items():
        pipe.set(_job(job_id), json.dumps(payload), ex=TTL_SECONDS)
    await pipe.execute()
