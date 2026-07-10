"""Roadmap management endpoints: list/read a persisted roadmap and update goal status.

Roadmaps are produced inside a chat turn (the generate_roadmap tool); these routes let the
frontend read them back grouped by phase and let the user track goal progress. All routes are
auth'd and ownership-checked.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.agent.models.roadmap import GOAL_STATUSES
from app.agent.schemas.agent_schema import (
    GoalRead,
    GoalStatusUpdate,
    RoadmapRead,
    RoadmapSummary,
)
from app.agent.services import roadmap_service
from app.core.database import get_session
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/roadmaps", response_model=list[RoadmapSummary])
async def list_roadmaps(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return roadmap_service.list_roadmaps(session, str(current_user.id))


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
async def patch_goal_status(
    goal_id: str,
    body: GoalStatusUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    if body.status not in GOAL_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"status must be one of {sorted(GOAL_STATUSES)}",
        )
    goal = roadmap_service.get_owned_goal(session, str(current_user.id), goal_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="Goal not found")
    updated = roadmap_service.update_goal_status(session, goal, body.status)
    return roadmap_service.goal_to_read(updated)
