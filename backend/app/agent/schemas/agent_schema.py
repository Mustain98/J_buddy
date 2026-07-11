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

# Canonical definition lives in the jobs domain; re-exported here so agent-side imports
# (tools, routes) keep working and the board/artifact reads share the same shape.
from app.jobs.schemas.job_schema import JobCard  # noqa: E402, F401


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
    summary: str = Field(description="One-line overview of the path")
    description: str = Field(
        description="2-4 sentence grounded overview: what this roadmap prepares the "
        "candidate for and how it approaches the target role/job"
    )
    goals: list[GoalDraft] = Field(
        description="Learning goals grouped into ordered phases, EXCLUDING skills already on the CV"
    )


class CoverLetterDraft(BaseModel):
    recipient: str = Field(description="Who it's addressed to, e.g. the employer or 'Hiring Manager'")
    subject: Optional[str] = None
    body: str = Field(description="The letter body, claiming only CV-supported experience")


# ── read / chat-artifact shapes (carry ids + status; type discriminator) ─────

class LinkItem(BaseModel):
    """A user-attached link on a goal (label optional, shown instead of the raw URL)."""
    label: Optional[str] = None
    url: str


class GoalRead(BaseModel):
    id: str
    phase: str
    phase_order: int
    order_in_phase: int
    title: str
    why: str
    skills: list[str] = Field(default_factory=list)
    resources: list[str] = Field(default_factory=list)
    notes: str = ""
    links: list[LinkItem] = Field(default_factory=list)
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
    description: str = ""
    job_id: Optional[str] = None
    job: Optional[JobCard] = None  # the referenced job, when the roadmap targets one
    phases: list[PhaseRead] = Field(default_factory=list)


class CoverLetterRead(BaseModel):
    type: Literal["cover_letter"] = "cover_letter"
    id: str
    recipient: str
    subject: Optional[str] = None
    body: str
    job_id: Optional[str] = None
    job: Optional[JobCard] = None  # the job this letter was drafted for


class GapAnalysis(BaseModel):
    type: Literal["gap_analysis"] = "gap_analysis"
    matched_skills: list[str] = Field(description="Job requirements the CV already satisfies")
    missing_skills: list[str] = Field(description="Job requirements not evidenced in the CV")
    summary: str = Field(description="Plain-language assessment of readiness for this job")


# Discriminated on `type` so a plain dict from a tool validates unambiguously.
Artifact = Annotated[
    Union[RoadmapRead, CoverLetterRead, GapAnalysis], Field(discriminator="type")
]


# ── direct generation request bodies (no chat) ───────────────────────────────

class RoadmapGenerateRequest(BaseModel):
    """At least one of job_id / target_role is required. With a job, the roadmap is
    grounded in (and recorded against) it; role-only builds a general roadmap."""
    job_id: Optional[str] = None  # internal id or the provider's external_id
    target_role: Optional[str] = None  # defaults to the job's title when omitted
    adjustments: Optional[str] = None


class CoverLetterGenerateRequest(BaseModel):
    job_id: str  # internal id or the provider's external_id
    adjustments: Optional[str] = None


# ── update request bodies (management endpoints) ─────────────────────────────

class GoalUpdate(BaseModel):
    """Partial goal edit — only the fields sent are applied."""
    title: Optional[str] = None
    why: Optional[str] = None
    notes: Optional[str] = None
    links: Optional[list[LinkItem]] = None
    skills: Optional[list[str]] = None
    resources: Optional[list[str]] = None
    status: Optional[str] = Field(
        default=None, description="One of: not_started | in_progress | completed"
    )


class RoadmapUpdate(BaseModel):
    """Partial roadmap-metadata edit (goals are edited via their own endpoint)."""
    target_role: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None


class CoverLetterUpdate(BaseModel):
    recipient: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None


class RoadmapSummary(BaseModel):
    """Compact row for GET /agent/roadmaps listing."""
    id: str
    target_role: str
    summary: str
    description: str = ""
    conversation_id: Optional[str] = None
    job_id: Optional[str] = None
    job: Optional[JobCard] = None  # attached by the listing service; None on ORM validate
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
    job: Optional[JobCard] = None  # attached by the listing service; None on ORM validate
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
