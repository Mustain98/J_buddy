from sqlmodel import select

from app.core.database import Session
from app.jobs.models.job import Job, utcnow
from app.jobs.schemas.job_schema import JobCreate, JobRead, JobSearchQuery
from app.jobs.providers.jsearch import get_jobs_with_query
from app.jobs.services.vectorstore import build_job_documents, index_job_documents


def resolve_job_id(session: Session, job_id: str | None) -> str | None:
    """Resolve a client/model-supplied id to our internal Job.id — accepts either the
    internal UUID or the provider's external_id. None when the job isn't stored."""
    if not job_id:
        return None
    job = session.get(Job, job_id)
    if job:
        return job.id
    job = session.exec(select(Job).where(Job.external_id == str(job_id))).first()
    return job.id if job else None


def getjobs(session: Session, params: JobSearchQuery) -> list[JobRead]:
    jobs = get_jobs_with_query(params)

    normalizedjobs: list[JobRead] = []
    upserted: dict[str, Job] = {}  # by job.id — a listing can repeat across pages
    for unrefined_job in jobs:
        job_highlights = unrefined_job.get("job_highlights") or {}

        job_data = JobCreate(
            external_id=unrefined_job["job_id"],

            employer_name=unrefined_job.get("employer_name"),
            employer_logo=unrefined_job.get("employer_logo"),
            employer_website=unrefined_job.get("employer_website"),
            job_publisher=unrefined_job.get("job_publisher"),

            job_title=unrefined_job.get("job_title"),
            job_description=unrefined_job.get("job_description"),
            job_employment_type=unrefined_job.get("job_employment_type"),
            job_employment_types=unrefined_job.get("job_employment_types"),
            job_is_remote=unrefined_job.get("job_is_remote"),

            job_apply_link=unrefined_job.get("job_apply_link"),
            job_apply_is_direct=unrefined_job.get("job_apply_is_direct"),
            apply_options=unrefined_job.get("apply_options"),
            job_google_link=unrefined_job.get("job_google_link"),

            job_posted_at=unrefined_job.get("job_posted_at"),
            job_posted_at_timestamp=unrefined_job.get("job_posted_at_timestamp"),
            job_posted_at_datetime_utc=unrefined_job.get("job_posted_at_datetime_utc"),

            job_location=unrefined_job.get("job_location"),
            job_city=unrefined_job.get("job_city"),
            job_state=unrefined_job.get("job_state"),
            job_country=unrefined_job.get("job_country"),
            job_latitude=unrefined_job.get("job_latitude"),
            job_longitude=unrefined_job.get("job_longitude"),

            job_benefits=unrefined_job.get("job_benefits"),
            job_benefits_strings=unrefined_job.get("job_benefits_strings"),

            job_salary=unrefined_job.get("job_salary"),
            job_salary_string=unrefined_job.get("job_salary_string"),
            job_min_salary=unrefined_job.get("job_min_salary"),
            job_max_salary=unrefined_job.get("job_max_salary"),
            job_salary_period=unrefined_job.get("job_salary_period"),

            qualifications=job_highlights.get("Qualifications", []),
            responsibilities=job_highlights.get("Responsibilities", []),
            benefits=job_highlights.get("Benefits", []),

            job_onet_soc=unrefined_job.get("job_onet_soc"),
            job_onet_job_zone=unrefined_job.get("job_onet_job_zone"),
            employer_reviews=unrefined_job.get("employer_reviews"),
        )

        # Upsert: reuse the row if this listing was already stored.
        job = session.exec(
            select(Job).where(Job.external_id == job_data.external_id)
        ).first()

        if job:
            for key, value in job_data.model_dump(exclude={"external_id"}).items():
                setattr(job, key, value)
            job.updated_at = utcnow()
        else:
            job = Job(**job_data.model_dump())
            session.add(job)

        upserted[job.id] = job
        # Build the response shape pre-commit — every field is already in memory, which
        # avoids a per-row refresh round trip after the single commit below.
        normalizedjobs.append(JobRead.model_validate(job))

    # Materialize the vector documents BEFORE committing — commit expires the ORM objects,
    # and reading them afterwards would lazy-refresh with one SELECT per job.
    docs_by_id = build_job_documents(list(upserted.values()))

    # One commit for the whole fetch (uncapped fetches upsert ~200 rows).
    session.commit()

    # Batch-embed after commit, best-effort: an embedding failure must not fail the fetch
    # (mirrors the CV route's tolerant indexing). Un-indexed jobs are re-indexed on the
    # next fetch that sees them.
    try:
        index_job_documents(docs_by_id)
    except Exception as e:
        print(f"[jobs] batch indexing failed ({len(docs_by_id)} jobs): {e}")

    return normalizedjobs