"""API + LLM schemas for the job agent.

Two families here:
- Request/response DTOs for the chat endpoints.
- Structured artifact shapes (Roadmap / CoverLetter / GapAnalysis) that double as the
  `with_structured_output` targets in `services/artifacts.py` — so the model is forced to
  return grounded, well-formed data instead of free-form prose.
"""

from datetime import datetime
from typing import Annotated, Any, Literal, Optional, Union

from pydantic import BaseModel, Field


# ── request ──────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    # Optional — the client never has to manage thread ids. Omitted/blank/unknown ids
    # continue the user's most recent conversation (created with a system uuid if none).
    conversation_id: Optional[str] = None
    # The job the user has selected, if any. Becomes this turn's default focus for
    # gap analysis / roadmap / cover letter and is injected into the system prompt.
    # Unknown ids are ignored rather than erroring.
    job_id: Optional[str] = None
    # Explicitly start a fresh thread instead of continuing the latest one.
    new_conversation: bool = False


# ── job cards (surfaced when a search tool runs) ─────────────────────────────

class JobCard(BaseModel):
    """Compact job for selectable cards. Mirrors `_job_payload` in suggestions/service.py."""
    id: str
    external_id: Optional[str] = None
    job_title: Optional[Any] = None
    employer_name: Optional[Any] = None
    employer_logo: Optional[Any] = None
    job_location: Optional[Any] = None
    job_description: Optional[Any] = None
    job_is_remote: Optional[Any] = None
    job_employment_type: Optional[Any] = None
    job_apply_link: Optional[Any] = None
    job_min_salary: Optional[Any] = None
    job_max_salary: Optional[Any] = None
    job_posted_at: Optional[Any] = None


# ── LLM draft shapes (with_structured_output targets — NO ids/status) ────────
# The model fills these in; ids, ordering, and goal status are assigned on persistence.

class GoalDraft(BaseModel):
    phase: str = Field(description="Phase label with a timeframe, e.g. 'Weeks 1-2'")
    title: str = Field(description="A concrete skill/topic to learn, e.g. 'LangChain'")
    why: str = Field(description="Why this matters for the target role, grounded in the job")
    skills: list[str] = Field(default_factory=list, description="Sub-skills to acquire")
    resources: list[str] = Field(
        default_factory=list, description="Concrete things to study/build (courses, projects)"
    )


class RoadmapDraft(BaseModel):
    target_role: str
    summary: str = Field(description="Short overview of the path")
    goals: list[GoalDraft] = Field(
        description="Learning goals grouped into ordered phases, EXCLUDING skills already on the CV"
    )


class CoverLetterDraft(BaseModel):
    recipient: str = Field(description="Who it's addressed to, e.g. the employer or 'Hiring Manager'")
    subject: Optional[str] = None
    body: str = Field(description="The letter body, claiming only CV-supported experience")


# ── read / chat-artifact shapes (carry ids + status; type discriminator) ─────

class GoalRead(BaseModel):
    id: str
    phase: str
    phase_order: int
    order_in_phase: int
    title: str
    why: str
    skills: list[str] = Field(default_factory=list)
    resources: list[str] = Field(default_factory=list)
    status: str


class PhaseRead(BaseModel):
    phase: str
    phase_order: int
    goals: list[GoalRead] = Field(default_factory=list)


class RoadmapRead(BaseModel):
    type: Literal["roadmap"] = "roadmap"
    id: str
    target_role: str
    summary: str
    phases: list[PhaseRead] = Field(default_factory=list)


class CoverLetterRead(BaseModel):
    type: Literal["cover_letter"] = "cover_letter"
    id: str
    recipient: str
    subject: Optional[str] = None
    body: str


class GapAnalysis(BaseModel):
    type: Literal["gap_analysis"] = "gap_analysis"
    matched_skills: list[str] = Field(description="Job requirements the CV already satisfies")
    missing_skills: list[str] = Field(description="Job requirements not evidenced in the CV")
    summary: str = Field(description="Plain-language assessment of readiness for this job")


# Discriminated on `type` so a plain dict from a tool validates unambiguously.
Artifact = Annotated[
    Union[RoadmapRead, CoverLetterRead, GapAnalysis], Field(discriminator="type")
]


# ── update request bodies (management endpoints) ─────────────────────────────

class GoalStatusUpdate(BaseModel):
    status: str = Field(description="One of: not_started | in_progress | completed")


class CoverLetterUpdate(BaseModel):
    recipient: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None


class RoadmapSummary(BaseModel):
    """Compact row for GET /agent/roadmaps listing."""
    id: str
    target_role: str
    summary: str
    conversation_id: Optional[str] = None
    job_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CoverLetterSummary(BaseModel):
    """Compact row for GET /agent/cover-letters listing."""
    id: str
    recipient: str
    subject: Optional[str] = None
    conversation_id: Optional[str] = None
    job_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── response ─────────────────────────────────────────────────────────────────

class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    jobs: list[JobCard] = Field(default_factory=list)
    artifact: Optional[Artifact] = None


# ── conversation listing / history ───────────────────────────────────────────

class ConversationRead(BaseModel):
    id: str
    title: str
    job_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MessageRead(BaseModel):
    id: str
    role: str
    content: str
    artifact: Optional[Any] = None
    created_at: datetime

    model_config = {"from_attributes": True}
