"""API schemas for the kanban job board."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.agent.schemas.agent_schema import CoverLetterSummary, RoadmapSummary
from app.jobs.schemas.job_schema import JobCard


class BoardItem(BaseModel):
    job_id: str
    status: str
    created_at: datetime
    updated_at: datetime
    job: JobCard


class BoardRead(BaseModel):
    """The board grouped by column."""
    saved: list[BoardItem] = Field(default_factory=list)
    applied: list[BoardItem] = Field(default_factory=list)
    accepted: list[BoardItem] = Field(default_factory=list)
    rejected: list[BoardItem] = Field(default_factory=list)


class SaveJobRequest(BaseModel):
    job_id: str  # internal id or the provider's external_id
    status: str = "saved"


class BoardStatusUpdate(BaseModel):
    status: str  # one of: saved | applied | accepted | rejected


class BoardRemoveResponse(BaseModel):
    """Removal result plus the artifacts tied to that job, so the frontend can ask the
    user whether to delete them too (re-call with ?delete_artifacts=true, or use the
    artifact DELETE endpoints)."""
    removed: bool
    deleted_artifacts: bool = False
    roadmaps: list[RoadmapSummary] = Field(default_factory=list)
    cover_letters: list[CoverLetterSummary] = Field(default_factory=list)
