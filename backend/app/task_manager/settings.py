"""arq worker entrypoint: `arq app.task_manager.settings.WorkerSettings`"""

from arq import cron
from arq.connections import RedisSettings
from redis.asyncio.retry import Retry
from redis.backoff import ExponentialBackoff
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError

from app.core.config import settings
from app.task_manager.tasks import (
    build_suggestion_pool,
    evict_stale_jobs,
    fetch_jobs_for_query,
    refill_suggestion_pool,
    regenerate_queries_for_user,
)


def arq_redis_settings() -> RedisSettings:
    """Redis settings tuned for Upstash over the public internet.

    arq's defaults assume a local Redis: a 1s connect timeout (too tight for a WAN TLS
    handshake) and no command retry. Upstash also resets long-lived TCP connections
    (idle culling / LB rotation), which surfaces as "Connection reset by peer".

    redis-py only retries a command when the error's class is listed in
    ``retry_on_error`` (see ``Redis._disconnect_raise``) — the ``retry`` policy alone
    is not enough. Without the reset/timeout classes whitelisted, one blip in the
    worker's poll loop kills the whole process. Used by both the worker and the API's
    lifespan pool so the two stay in sync.
    """
    rs = RedisSettings.from_dsn(settings.REDIS_URL)
    rs.conn_timeout = 10
    rs.conn_retries = 10
    rs.conn_retry_delay = 2
    rs.retry = Retry(ExponentialBackoff(cap=3, base=0.5), retries=5)
    # NB: never set retry_on_timeout=True — redis-py appends TimeoutError to *this*
    # list on every connection it builds, growing it unboundedly. Timeouts are
    # whitelisted explicitly below instead.
    rs.retry_on_error = [
        RedisConnectionError,   # covers "reset by peer" once redis-py wraps it
        RedisTimeoutError,
        ConnectionError,        # builtin: ConnectionResetError, BrokenPipeError, …
        TimeoutError,
    ]
    return rs


class WorkerSettings:
    functions = [
        fetch_jobs_for_query,
        regenerate_queries_for_user,
        build_suggestion_pool,
        refill_suggestion_pool,
    ]
    # Cron coroutines must not also appear in `functions`.
    cron_jobs = [cron(evict_stale_jobs, hour=3, minute=0)]
    redis_settings = arq_redis_settings()
    # Caps concurrent JSearch calls so a batch of queries doesn't trip the provider's 429.
    max_jobs = 5
    job_timeout = 120
