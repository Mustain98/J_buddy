import asyncio
from datetime import timedelta

from fastapi import HTTPException
from sqlmodel import Session,col,delete,select

from app.board.models.saved_job import SavedJob
from app.core.database import engine
from app.jobs.models.job import Job
from app.jobs.schemas.job_schema import JobSearchQuery
from app.jobs.services.job_query_service import write_traces
from app.jobs.services.job_service import getjobs
from app.jobs.services.vectorstore import get_job_store
from app.query_manager.models.query import Query,QueryJobTrace,utcnow
from app.query_manager.services.query_service import regenerate_queries
from app.suggestions.pool import invalidate_pool, write_pool
from app.suggestions.service import build_pool_rows
# The worker never imports `main`, so no route pulls this model in. Without it the
# `users` table is missing from SQLModel.metadata and resolving the
# cv_queries.user_id -> users.id foreign key raises NoReferencedTableError.
from app.user.models.user import User  # noqa: F401

# Listings not re-seen in a search for this long are treated as dead.
_JOB_TTL_DAYS = 7

def _fetch_and_trace(query_id: str, query_text: str) -> int:
    # Schema default num_pages=20 (the JSearch max) — fetch as deep as the provider allows.
    params = JobSearchQuery(query=query_text)
    # The task owns its session — `get_session` is a FastAPI generator dependency.
    with Session(engine) as session:
        jobs = getjobs(session, params)  # upserts Job rows and vectorizes each one
        return write_traces(session, query_id, [job.id for job in jobs])


async def fetch_jobs_for_query(ctx, query_id: str, query_text: str) -> int:
    # `getjobs` is sync all the way down (requests + sync httpx embeddings), so running it
    # inline would block the worker's event loop for the whole JSearch + embed round trip.
    return await asyncio.to_thread(_fetch_and_trace, query_id, query_text)


async def regenerate_queries_for_user(ctx, user_id: str) -> int:
    """Rebuild the user's query set from CV + their searches, then re-fetch jobs."""
    try:
        with Session(engine) as session:
            queries = await regenerate_queries(session, user_id)
            # Read the values out before the session closes.
            payload = [(q.id, q.query) for q in queries]
    except HTTPException as e:
        # No CV yet (404), or the LLM failed (502). Nothing to regenerate.
        print(f"[worker] regenerate skipped for {user_id}: {e.detail}")
        return 0

    redis = ctx["redis"]  # arq hands the pool to every task
    for query_id, query_text in payload:
        await redis.enqueue_job("fetch_jobs_for_query", query_id, query_text)

    # The query set changed, so the suggestion pool is stale — drop it, rebuild lazily.
    await invalidate_pool(redis, user_id)
    return len(payload)


def _recollect_user_jobs(user_id: str) -> None:
    """Re-run the user's queries to refresh the jobs collection the pool reads from."""
    with Session(engine) as session:
        queries = session.exec(
            select(Query.id, Query.query).where(Query.user_id == user_id)
        ).all()
    for query_id, query_text in queries:
        _fetch_and_trace(query_id, query_text)


async def build_suggestion_pool(ctx, user_id: str) -> int:
    """Rank the jobs collection against the user's CV and store the pool in Redis.
    Reads are paginated and non-destructive, so there is no served-set filtering."""
    redis = ctx["redis"]
    try:
        rows = await asyncio.to_thread(build_pool_rows, user_id)
    except HTTPException as e:
        print(f"[worker] pool build skipped for {user_id}: {e.detail}")
        return 0
    return await write_pool(redis, user_id, rows)


async def refill_suggestion_pool(ctx, user_id: str) -> int:
    """Sliding-window refill: recollect jobs, then rebuild the pool."""
    await asyncio.to_thread(_recollect_user_jobs, user_id)
    return await build_suggestion_pool(ctx, user_id)


def _evict_stale_jobs() -> tuple[int, list[tuple[str, str]]]:
    cutoff = utcnow() - timedelta(days=_JOB_TTL_DAYS)
    with Session(engine) as session:
        # Jobs on anyone's kanban board are pinned — the user saved/applied to them, so
        # they must survive even when the provider stops returning the listing.
        stale_ids = session.exec(
            select(Job.id).where(
                Job.updated_at < cutoff,
                ~col(Job.id).in_(select(SavedJob.job_id)),
            )
        ).all()
        if not stale_ids:
            return 0, []

        # Read the affected queries BEFORE deleting — the cascade wipes the traces.
        affected = session.exec(
            select(Query.id, Query.query)
            .join(QueryJobTrace, QueryJobTrace.query_id == Query.id)
            .where(col(QueryJobTrace.job_id).in_(stale_ids))
            .distinct()
        ).all()

        session.exec(delete(Job).where(col(Job.id).in_(stale_ids)))  # traces cascade
        session.commit()

    get_job_store().delete(ids=list(stale_ids))  # drop their vectors too
    return len(stale_ids), [(row[0], row[1]) for row in affected]


async def evict_stale_jobs(ctx) -> int:
    """Daily cron: drop listings not re-seen in 7 days, then re-run the queries that found them."""
    evicted, affected = await asyncio.to_thread(_evict_stale_jobs)

    redis = ctx["redis"]
    for query_id, query_text in affected:
        await redis.enqueue_job("fetch_jobs_for_query", query_id, query_text)

    print(f"[worker] evicted {evicted} stale jobs, re-queued {len(affected)} queries")
    return evicted
