"""Chat persistence for the job agent: a Conversation holds an ordered list of Messages.

Follows the app's table conventions (UUID string PKs, str user_id FK -> users.id,
tz-aware timestamps). Messages carry optional JSONB `tool_calls` (what the model asked
to run) and `artifact` (a structured roadmap / cover letter / gap analysis) so the
frontend can re-render them and refinement turns can reference the prior draft.
"""

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel
from sqlalchemy.dialects.postgresql import JSONB

# Message roles.
ROLE_USER = "user"
ROLE_ASSISTANT = "assistant"
ROLE_TOOL = "tool"
ROLE_SYSTEM = "system"


def _uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Conversation(SQLModel, table=True):
    __tablename__ = "agent_conversations"

    id: str = Field(primary_key=True, default_factory=_uuid)
    user_id: str = Field(foreign_key="users.id", nullable=False, index=True)
    # The job in focus for this thread, if the user selected one. Nullable.
    job_id: Optional[str] = Field(default=None, foreign_key="jobs.id", nullable=True)
    title: str = Field(default="New chat", max_length=200)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    # default_factory only fires on insert — update paths must set this explicitly.
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class Message(SQLModel, table=True):
    __tablename__ = "agent_messages"

    id: str = Field(primary_key=True, default_factory=_uuid)
    conversation_id: str = Field(
        foreign_key="agent_conversations.id", ondelete="CASCADE", nullable=False, index=True
    )
    role: str = Field(nullable=False)  # user | assistant | tool | system
    content: str = Field(default="")
    # What the assistant asked to run this turn (list of tool-call dicts), if any.
    tool_calls: Optional[Any] = Field(default=None, sa_column=Column(JSONB, nullable=True))
    # A structured artifact produced this turn (roadmap / cover letter / gap analysis).
    artifact: Optional[Any] = Field(default=None, sa_column=Column(JSONB, nullable=True))
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
