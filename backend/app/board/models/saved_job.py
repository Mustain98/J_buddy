"""Kanban board entry: one row per (user, job), carrying the column the job sits in.

Jobs land here automatically when the user commits to them in chat (selects one as the
conversation focus, or generates a roadmap / cover letter for it) and manually via
POST /board/jobs. Jobs on anyone's board are excluded from the daily eviction.
"""

from datetime import datetime, timezone
from typing import Optional
import uuid

from sqlalchemy import Column, DateTime, UniqueConstraint
from sqlmodel import Field, SQLModel

# Board columns.
BOARD_SAVED = "saved"
BOARD_APPLIED = "applied"
BOARD_ACCEPTED = "accepted"
BOARD_REJECTED = "rejected"
BOARD_STATUSES = {BOARD_SAVED, BOARD_APPLIED, BOARD_ACCEPTED, BOARD_REJECTED}


def _uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SavedJob(SQLModel, table=True):
    __tablename__ = "saved_jobs"

    # One board entry per (user, job) — re-saving moves/keeps it, never duplicates.
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_saved_job"),)

    id: str = Field(primary_key=True, default_factory=_uuid)
    user_id: str = Field(foreign_key="users.id", nullable=False, index=True)
    job_id: str = Field(foreign_key="jobs.id", ondelete="CASCADE", nullable=False, index=True)
    status: str = Field(default=BOARD_SAVED, index=True)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    # default_factory only fires on insert — update paths must set this explicitly.
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
