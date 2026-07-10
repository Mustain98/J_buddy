"""Build a user's suggestion-pool rows: semantic-search the whole `jobs` collection with the
CV, then fit-score each hit. Synchronous (pgvector + Jina embed + DB) — callers wrap it in
``asyncio.to_thread``.
"""

from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.core.database import engine
from app.cv.services.db_service import fetch_resume_from_db
from app.jobs.models.job import Job
from app.jobs.services.vectorstore import get_job_store
from app.query_manager.services.query_service import _cv_summary
from app.suggestions.fitscorer import build_reason, compute_fit, keyword_score, normalize_terms

POOL_SIZE = 200  # 20 pages at the default page size of 10


def _cv_terms(resume: dict) -> list[str]:
    """Keyword-match vocabulary: CV skills + past role titles."""
    terms = list(resume.get("skills") or [])
    terms += [e.get("role") for e in resume.get("experience") or [] if e.get("role")]
    return normalize_terms(terms)


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return ", ".join(_as_text(v) for v in value)
    return str(value)


def _job_match_text(job: Job) -> str:
    return " \n".join(
        _as_text(v)
        for v in (job.job_title, job.job_description, job.qualifications, job.responsibilities)
    )


def _job_payload(job: Job) -> dict:
    """JSON-safe subset stored once per job and shown to the frontend."""
    return {
        "id": job.id,
        "external_id": job.external_id,
        "job_title": job.job_title,
        "employer_name": job.employer_name,
        "employer_logo": job.employer_logo,
        "job_location": job.job_location,
        "job_description": job.job_description,
        "job_is_remote": job.job_is_remote,
        "job_employment_type": job.job_employment_type,
        "job_apply_link": job.job_apply_link,
        "job_salary": job.job_salary,
        "job_min_salary": job.job_min_salary,
        "job_max_salary": job.job_max_salary,
        "job_posted_at": job.job_posted_at,
        "qualifications": job.qualifications,
        "responsibilities": job.responsibilities,
    }


def score_job_for_user(user_id: str, job_id: str) -> dict | None:
    """Fit-score a single job for a user. Returns None when the job doesn't exist;
    returns the payload with ``fit=None`` when the user has no CV yet."""
    with Session(engine) as session:
        job = session.get(Job, job_id)
        if job is None:
            return None
        try:
            resume = fetch_resume_from_db(session, user_id)
        except HTTPException:
            return {
                "job_id": job.id,
                "fit": None,
                "reason": "Upload a CV to get a fit score.",
                "matched": [],
                "payload": _job_payload(job),
            }
        cv_terms = _cv_terms(resume)
        cv_text = _cv_summary(resume)

    # One embed + one pgvector lookup scoped to this job's vector.
    hits = get_job_store().similarity_search_with_relevance_scores(
        cv_text, k=1, filter={"job_id": {"$eq": job_id}},
    )
    sem = hits[0][1] if hits else 0.0  # unindexed job -> keyword-only score
    kw, matched = keyword_score(cv_terms, _job_match_text(job))
    return {
        "job_id": job.id,
        "fit": compute_fit(kw, sem),
        "reason": build_reason(matched, len(cv_terms), sem),
        "matched": matched,
        "payload": _job_payload(job),
    }


def build_pool_rows(user_id: str) -> list[dict]:
    """Ranked pool rows for a user. Raises HTTPException(404) if the user has no CV."""
    with Session(engine) as session:
        resume = fetch_resume_from_db(session, user_id)  # 404 if no CV
        cv_terms = _cv_terms(resume)
        cv_text = _cv_summary(resume)

        store = get_job_store()
        hits = store.similarity_search_with_relevance_scores(cv_text, k=POOL_SIZE)
        semantic = {doc.metadata["job_id"]: score for doc, score in hits}
        if not semantic:
            return []

        jobs = session.exec(select(Job).where(col(Job.id).in_(list(semantic)))).all()

    rows: list[dict] = []
    for job in jobs:
        kw, matched = keyword_score(cv_terms, _job_match_text(job))
        sem = semantic.get(job.id, 0.0)
        rows.append({
            "job_id": job.id,
            "fit": compute_fit(kw, sem),
            "reason": build_reason(matched, len(cv_terms), sem),
            "matched": matched,
            "payload": _job_payload(job),
        })

    rows.sort(key=lambda r: r["fit"], reverse=True)
    return rows[:POOL_SIZE]


def payloads_from_db(job_ids: list[str]) -> dict[str, dict]:
    """Hydrate shared job payloads that TTL'd out of Redis. Ids whose job row was evicted
    are simply absent from the result."""
    if not job_ids:
        return {}
    with Session(engine) as session:
        jobs = session.exec(select(Job).where(col(Job.id).in_(job_ids))).all()
    return {job.id: _job_payload(job) for job in jobs}
