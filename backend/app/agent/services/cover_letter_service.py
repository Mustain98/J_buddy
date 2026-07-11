"""Cover-letter persistence: one evolving draft per conversation (direct generation keys
on the job instead), updated in place on refinement and editable via the PATCH endpoint.
"""

from sqlmodel import Session, col, desc, select

from app.agent.models.cover_letter import CoverLetter, utcnow
from app.agent.schemas.agent_schema import (
    CoverLetterDraft,
    CoverLetterRead,
    CoverLetterSummary,
    CoverLetterUpdate,
)
from app.jobs.models.job import Job
from app.jobs.schemas.job_schema import JobCard


def upsert_cover_letter(
    session: Session,
    user_id: str,
    conversation_id: str | None,
    job_id: str | None,
    draft: CoverLetterDraft,
) -> CoverLetter:
    # Chat: one letter per conversation. Direct (no conversation): one letter per job,
    # so regenerating for the same job updates in place.
    conditions = [CoverLetter.user_id == user_id]
    if conversation_id:
        conditions.append(CoverLetter.conversation_id == conversation_id)
    else:
        conditions.append(col(CoverLetter.conversation_id).is_(None))
        if job_id:
            conditions.append(CoverLetter.job_id == job_id)
        else:
            conditions.append(col(CoverLetter.job_id).is_(None))
    existing = session.exec(
        select(CoverLetter).where(*conditions).order_by(desc(CoverLetter.updated_at))
    ).first()

    if existing is None:
        cover = CoverLetter(
            user_id=user_id,
            conversation_id=conversation_id,
            job_id=job_id,
            recipient=draft.recipient or "Hiring Manager",
            subject=draft.subject,
            body=draft.body or "",
        )
        session.add(cover)
        session.commit()
        session.refresh(cover)
        return cover

    existing.recipient = draft.recipient or existing.recipient
    existing.subject = draft.subject
    existing.body = draft.body or ""
    if job_id:
        existing.job_id = job_id
    existing.updated_at = utcnow()
    session.add(existing)
    session.commit()
    session.refresh(existing)
    return existing


def get_cover_letter_read(session: Session, cover_letter_id: str) -> CoverLetterRead | None:
    cover = session.get(CoverLetter, cover_letter_id)
    if cover is None:
        return None
    job = session.get(Job, cover.job_id) if cover.job_id else None
    return CoverLetterRead(
        id=cover.id,
        recipient=cover.recipient,
        subject=cover.subject,
        body=cover.body,
        job_id=cover.job_id,
        job=JobCard.model_validate(job) if job else None,
    )


def list_cover_letters(session: Session, user_id: str) -> list[CoverLetter]:
    return session.exec(
        select(CoverLetter)
        .where(CoverLetter.user_id == user_id)
        .order_by(desc(CoverLetter.updated_at))
    ).all()


def list_cover_letter_summaries(session: Session, user_id: str) -> list[CoverLetterSummary]:
    """Listing rows with the referenced job's card attached (one batched job select)."""
    covers = list_cover_letters(session, user_id)
    job_ids = [c.job_id for c in covers if c.job_id]
    jobs: dict[str, Job] = {}
    if job_ids:
        jobs = {
            j.id: j
            for j in session.exec(select(Job).where(col(Job.id).in_(job_ids))).all()
        }
    out = []
    for c in covers:
        summary = CoverLetterSummary.model_validate(c)
        job = jobs.get(c.job_id) if c.job_id else None
        if job:
            summary.job = JobCard.model_validate(job)
        out.append(summary)
    return out


def get_owned_cover_letter(
    session: Session, user_id: str, cover_letter_id: str
) -> CoverLetter | None:
    cover = session.get(CoverLetter, cover_letter_id)
    if cover is None or cover.user_id != user_id:
        return None
    return cover


def update_cover_letter(
    session: Session, cover: CoverLetter, patch: CoverLetterUpdate
) -> CoverLetter:
    if patch.recipient is not None:
        cover.recipient = patch.recipient
    if patch.subject is not None:
        cover.subject = patch.subject
    if patch.body is not None:
        cover.body = patch.body
    cover.updated_at = utcnow()
    session.add(cover)
    session.commit()
    session.refresh(cover)
    return cover


def delete_cover_letter(session: Session, cover: CoverLetter) -> None:
    session.delete(cover)
    session.commit()
