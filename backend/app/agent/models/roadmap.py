"""Persisted preparation roadmap: a Roadmap parent with ordered RoadmapGoal children.

Mirrors the Resume -> section parent/child pattern (app/cv/models/cv.py) and the app's
UUID-string PK + tz-aware utcnow() conventions. A roadmap is tied to the conversation that
produced it (nullable) so chat refinement updates it in place instead of creating a new one.
Goal `status` is user-managed via the PATCH endpoint and preserved across refinements.
"""

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from sqlalchemy import Column, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

# Goal progress states.
STATUS_NOT_STARTED = "not_started"
STATUS_IN_PROGRESS = "in_progress"
STATUS_COMPLETED = "completed"
GOAL_STATUSES = {STATUS_NOT_STARTED, STATUS_IN_PROGRESS, STATUS_COMPLETED}


def _uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Roadmap(SQLModel, table=True):
    __tablename__ = "agent_roadmaps"

    id: str = Field(primary_key=True, default_factory=_uuid)
    user_id: str = Field(foreign_key="users.id", nullable=False, index=True)
    # The thread this roadmap belongs to — used to update it in place on refinement. Nullable.
    conversation_id: Optional[str] = Field(
        default=None, foreign_key="agent_conversations.id", nullable=True, index=True
    )
    job_id: Optional[str] = Field(default=None, foreign_key="jobs.id", nullable=True)
    target_role: str = Field(nullable=False)
    summary: str = Field(default="")
    # Fuller grounded overview (what the roadmap is for, how it approaches the target) —
    # distinct from the one-line summary. NOTE: added after the table first shipped;
    # create_all never ALTERs, so existing DBs need
    #   ALTER TABLE agent_roadmaps ADD COLUMN IF NOT EXISTS description TEXT NOT NULL DEFAULT ''
    description: str = Field(default="")
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    # default_factory only fires on insert — update paths must set this explicitly.
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class RoadmapGoal(SQLModel, table=True):
    __tablename__ = "agent_roadmap_goals"

    id: str = Field(primary_key=True, default_factory=_uuid)
    roadmap_id: str = Field(
        foreign_key="agent_roadmaps.id", ondelete="CASCADE", nullable=False, index=True
    )
    # Free-text phase label the LLM assigns, e.g. "Weeks 1-2".
    phase: str = Field(default="")
    phase_order: int = Field(default=0)       # order of the phase (first-appearance)
    order_in_phase: int = Field(default=0)    # order of this goal within its phase
    title: str = Field(nullable=False)
    why: str = Field(default="")
    skills: Optional[Any] = Field(default=None, sa_column=Column(JSONB, nullable=True))
    resources: Optional[Any] = Field(default=None, sa_column=Column(JSONB, nullable=True))
    # User-owned fields (like `status`): never written by the LLM, preserved across
    # refinements. `links` is a JSONB list of {"label": str|null, "url": str}.
    # NOTE: added after the table first shipped; create_all never ALTERs, so existing DBs need
    #   ALTER TABLE agent_roadmap_goals ADD COLUMN IF NOT EXISTS notes TEXT NOT NULL DEFAULT '';
    #   ALTER TABLE agent_roadmap_goals ADD COLUMN IF NOT EXISTS links JSONB;
    notes: str = Field(default="")
    links: Optional[Any] = Field(default=None, sa_column=Column(JSONB, nullable=True))
    status: str = Field(default=STATUS_NOT_STARTED, index=True)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
