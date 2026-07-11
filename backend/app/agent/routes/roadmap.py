"""Roadmap endpoints: list/read persisted roadmaps, generate one directly from a job or
target role (no chat), edit roadmap metadata and goals, and delete roadmaps/goals.

Roadmaps also come out of chat turns (the generate_roadmap tool); either way the frontend
reads them back grouped by phase and the user tracks goal progress. All routes are auth'd
and ownership-checked.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.agent.models.roadmap import GOAL_STATUSES
from app.agent.schemas.agent_schema import (
    GoalRead,
    GoalUpdate,
    RoadmapGenerateRequest,
    RoadmapRead,
    RoadmapSummary,
    RoadmapUpdate,
)
from app.agent.services import artifacts, roadmap_service
from app.board import service as board_service
from app.core.database import get_session
from app.jobs.models.job import Job
from app.jobs.services.job_service import resolve_job_id
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/roadmaps", response_model=list[RoadmapSummary])
async def list_roadmaps(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return roadmap_service.list_roadmap_summaries(session, str(current_user.id))


@router.post("/roadmaps/generate", response_model=RoadmapRead)
async def generate_roadmap(
    body: RoadmapGenerateRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Generate (or regenerate, updating in place) a roadmap without going through chat.
    Grounded in the job when one is given; role-only builds a general roadmap."""
    user_id = str(current_user.id)

    job_id = None
    job = None
    if body.job_id:
        job_id = resolve_job_id(session, body.job_id)
        if job_id is None:
            raise HTTPException(status_code=404, detail="Job not found")
        job = session.get(Job, job_id)

    target_role = (body.target_role or "").strip()
    if not target_role and job is not None:
        target_role = str(job.job_title or "").strip()
    if not target_role:
        raise HTTPException(
            status_code=422, detail="Provide a job_id or a target_role"
        )

    draft = await artifacts.generate_roadmap(
        session, user_id, target_role, job_id=job_id, adjustments=body.adjustments
    )
    roadmap = roadmap_service.upsert_roadmap(session, user_id, None, job_id, draft)
    if job_id:
        board_service.ensure_saved(session, user_id, job_id)
    return roadmap_service.get_roadmap_read(session, roadmap.id)


@router.get("/roadmaps/{roadmap_id}", response_model=RoadmapRead)
async def get_roadmap(
    roadmap_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    owned = roadmap_service.get_owned_roadmap(session, str(current_user.id), roadmap_id)
    if owned is None:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    return roadmap_service.get_roadmap_read(session, roadmap_id)


@router.patch("/roadmaps/{roadmap_id}", response_model=RoadmapRead)
async def patch_roadmap(
    roadmap_id: str,
    body: RoadmapUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    owned = roadmap_service.get_owned_roadmap(session, str(current_user.id), roadmap_id)
    if owned is None:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    roadmap_service.update_roadmap(session, owned, body)
    return roadmap_service.get_roadmap_read(session, roadmap_id)


@router.delete("/roadmaps/{roadmap_id}", status_code=204)
async def delete_roadmap(
    roadmap_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    owned = roadmap_service.get_owned_roadmap(session, str(current_user.id), roadmap_id)
    if owned is None:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    roadmap_service.delete_roadmap(session, owned)


@router.get("/roadmaps/{roadmap_id}/goals", response_model=list[GoalRead])
async def get_roadmap_goals(
    roadmap_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    owned = roadmap_service.get_owned_roadmap(session, str(current_user.id), roadmap_id)
    if owned is None:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    goals = roadmap_service.list_goals(session, roadmap_id)
    return [roadmap_service.goal_to_read(g) for g in goals]


@router.patch("/goals/{goal_id}", response_model=GoalRead)
async def patch_goal(
    goal_id: str,
    body: GoalUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    if body.status is not None and body.status not in GOAL_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"status must be one of {sorted(GOAL_STATUSES)}",
        )
    goal = roadmap_service.get_owned_goal(session, str(current_user.id), goal_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="Goal not found")
    updated = roadmap_service.update_goal(session, goal, body)
    return roadmap_service.goal_to_read(updated)


@router.delete("/goals/{goal_id}", status_code=204)
async def delete_goal(
    goal_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    goal = roadmap_service.get_owned_goal(session, str(current_user.id), goal_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="Goal not found")
    roadmap_service.delete_goal(session, goal)
