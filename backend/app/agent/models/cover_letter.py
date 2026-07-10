"""Persisted cover letter, one evolving draft per conversation.

Follows the app's UUID-string PK + tz-aware utcnow() conventions. Tied to the conversation
that produced it (nullable) so chat refinement updates it in place; editable directly via the
PATCH endpoint.
"""

from datetime import datetime, timezone
from typing import Optional
import uuid

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


def _uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CoverLetter(SQLModel, table=True):
    __tablename__ = "agent_cover_letters"

    id: str = Field(primary_key=True, default_factory=_uuid)
    user_id: str = Field(foreign_key="users.id", nullable=False, index=True)
    conversation_id: Optional[str] = Field(
        default=None, foreign_key="agent_conversations.id", nullable=True, index=True
    )
    job_id: Optional[str] = Field(default=None, foreign_key="jobs.id", nullable=True)
    recipient: str = Field(default="Hiring Manager")
    subject: Optional[str] = Field(default=None)
    body: str = Field(default="")
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    # default_factory only fires on insert — update paths must set this explicitly.
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
