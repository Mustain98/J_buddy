import asyncio

from arq.connections import ArqRedis
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.core.database import get_session
from app.jobs.schemas.job_schema import JobRead, JobSearchQuery
from app.jobs.services.job_service import getjobs as get_jobs
from app.jobs.services.job_query_service import (
    save_searched_query,
    should_regenerate,
    write_traces,
)
from app.suggestions.pool import cached_item, invalidate_pool
from app.suggestions.schemas import SuggestionItem
from app.suggestions.service import score_job_for_user
from app.task_manager.deps import get_arq
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/get_live_jobs", response_model=list[JobRead])
async def getjobs(
    params: JobSearchQuery,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    arq: ArqRedis = Depends(get_arq),
):
    user_id = str(current_user.id)

    # get_jobs is sync (requests + sync httpx embeddings) — keep it off the event loop.
    jobs = await asyncio.to_thread(get_jobs, session, params)

    # Link the jobs to the query that found them, so eviction can re-fetch them later.
    query, changed = save_searched_query(session, params.query, user_id)
    write_traces(session, query.id, [job.id for job in jobs])

    # A genuinely new/promoted query makes the suggestion pool stale — drop it.
    if changed:
        await invalidate_pool(arq, user_id)

    if should_regenerate(session, user_id):
        await arq.enqueue_job("regenerate_queries_for_user", user_id)

    return jobs


@router.get("/{job_id}", response_model=SuggestionItem)
async def get_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    arq: ArqRedis = Depends(get_arq),
):
    """One job with the current user's fit score attached."""
    user_id = str(current_user.id)

    # Fast path: the suggestion pool already scored this job for this user.
    cached = await cached_item(arq, user_id, job_id)
    if cached is not None:
        return cached

    # Miss: compute fresh (1 CV embed + 1 pgvector lookup + keyword match).
    result = await asyncio.to_thread(score_job_for_user, user_id, job_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return SuggestionItem(
        job_id=result["job_id"],
        fit=result["fit"],
        reason=result["reason"],
        matched=result["matched"],
        job=result["payload"],
    )


