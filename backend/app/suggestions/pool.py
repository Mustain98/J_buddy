"""Redis operations for the per-user suggestion pool.

Layout (all keys expire after ``TTL_SECONDS``):
- ``pool:{uid}``    ZSET  member=job_id score=fit
- ``meta:{uid}``    HASH  job_id -> {"fit","reason","matched"}
- ``served:{uid}``  SET   job_ids already handed out
- ``job:{id}``      STR   JSON payload, shared across all users

The client is arq's pool (``ArqRedis`` is a ``redis.asyncio.Redis``); responses are bytes.
"""

import json

from redis.asyncio import Redis

TTL_SECONDS = 3 * 24 * 60 * 60  # 3 days
REFILL_THRESHOLD = 10
DEFAULT_LIMIT = 10


def _pool(uid: str) -> str: return f"pool:{uid}"
def _meta(uid: str) -> str: return f"meta:{uid}"
def _served(uid: str) -> str: return f"served:{uid}"
def _job(job_id: str) -> str: return f"job:{job_id}"


async def pool_exists(redis: Redis, user_id: str) -> bool:
    return bool(await redis.exists(_pool(user_id)))


async def served_ids(redis: Redis, user_id: str) -> list[str]:
    members = await redis.smembers(_served(user_id))
    return [m.decode() if isinstance(m, bytes) else m for m in members]


async def invalidate_pool(redis: Redis, user_id: str) -> None:
    """Drop the per-user pool so it rebuilds on next read. Shared job payloads are left."""
    await redis.delete(_pool(user_id), _meta(user_id), _served(user_id))


async def write_pool(redis: Redis, user_id: str, rows: list[dict]) -> int:
    """Replace the user's ranked pool. Preserves the served set (rebuilds exclude it)."""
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
    pipe.expire(_served(user_id), TTL_SECONDS)  # no-op if the set doesn't exist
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


async def take_batch(redis: Redis, user_id: str, limit: int) -> tuple[list[dict], int]:
    """Pop the top-``limit`` jobs by fit, mark them served, return (items, remaining)."""
    ranked = await redis.zrevrange(_pool(user_id), 0, limit - 1, withscores=True)
    if not ranked:
        return [], 0

    ids = [(m.decode() if isinstance(m, bytes) else m) for m, _ in ranked]
    payloads = await redis.mget([_job(i) for i in ids])
    reasons = await redis.hmget(_meta(user_id), ids)

    items: list[dict] = []
    shown: list[str] = []
    for job_id, payload, meta in zip(ids, payloads, reasons):
        if payload is None:  # payload TTL'd out — drop from pool, don't serve
            continue
        info = json.loads(meta) if meta else {}
        items.append({
            "job_id": job_id,
            "fit": info.get("fit"),
            "reason": info.get("reason"),
            "matched": info.get("matched", []),
            "job": json.loads(payload),
        })
        shown.append(job_id)

    pipe = redis.pipeline(transaction=False)
    pipe.zrem(_pool(user_id), *ids)  # remove every id we pulled, shown or expired
    if shown:
        pipe.sadd(_served(user_id), *shown)
        pipe.expire(_served(user_id), TTL_SECONDS)
    pipe.zcard(_pool(user_id))
    results = await pipe.execute()

    remaining = int(results[-1])
    return items, remaining
