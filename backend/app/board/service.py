"""Board persistence: auto-save (``ensure_saved``), column moves, and the association
lookup used by the removal prompt.
"""

from sqlmodel import Session, select

from app.agent.models.cover_letter import CoverLetter
from app.agent.models.roadmap import Roadmap
from app.board.models.saved_job import BOARD_SAVED, SavedJob, utcnow
from app.jobs.models.job import Job


def get_entry(session: Session, user_id: str, job_id: str) -> SavedJob | None:
    return session.exec(
        select(SavedJob).where(SavedJob.user_id == user_id, SavedJob.job_id == job_id)
    ).first()


def ensure_saved(session: Session, user_id: str, job_id: str) -> None:
    """Auto-save hook: put the job on the board in ``saved`` if it isn't there yet.
    A job already on the board is left exactly where the user put it. Best-effort —
    swallows races on the (user, job) unique constraint."""
    if get_entry(session, user_id, job_id) is not None:
        return
    try:
        session.add(SavedJob(user_id=user_id, job_id=job_id))
        session.commit()
    except Exception:
        session.rollback()  # concurrent turn already saved it — fine


def save_job(session: Session, user_id: str, job_id: str, status: str = BOARD_SAVED) -> SavedJob:
    """Manual save: create the entry, or move an existing one to ``status``."""
    entry = get_entry(session, user_id, job_id)
    if entry is None:
        entry = SavedJob(user_id=user_id, job_id=job_id, status=status)
    else:
        entry.status = status
        entry.updated_at = utcnow()
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry


def set_status(session: Session, entry: SavedJob, status: str) -> SavedJob:
    entry.status = status
    entry.updated_at = utcnow()
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry


def remove_entry(session: Session, entry: SavedJob) -> None:
    session.delete(entry)
    session.commit()


def list_board(session: Session, user_id: str) -> list[tuple[SavedJob, Job]]:
    """All of a user's board entries with their jobs, newest activity first."""
    return session.exec(
        select(SavedJob, Job)
        .join(Job, SavedJob.job_id == Job.id)
        .where(SavedJob.user_id == user_id)
        .order_by(SavedJob.updated_at.desc())  # type: ignore[attr-defined]
    ).all()


def associations(
    session: Session, user_id: str, job_id: str
) -> tuple[list[Roadmap], list[CoverLetter]]:
    """Artifacts generated for this job — surfaced when the user removes it from the
    board so the frontend can ask whether to delete them too."""
    roadmaps = session.exec(
        select(Roadmap).where(Roadmap.user_id == user_id, Roadmap.job_id == job_id)
    ).all()
    cover_letters = session.exec(
        select(CoverLetter).where(CoverLetter.user_id == user_id, CoverLetter.job_id == job_id)
    ).all()
    return list(roadmaps), list(cover_letters)
