"""Kanban board endpoints: view the board, save/move/remove jobs.

Removal returns the roadmaps / cover letters generated for that job so the frontend can
ask the user whether to delete those too — pass ``delete_artifacts=true`` to cascade in
one call.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.agent.schemas.agent_schema import CoverLetterSummary, RoadmapSummary
from app.board import service as board_service
from app.board.models.saved_job import BOARD_STATUSES, SavedJob
from app.board.schemas import (
    BoardItem,
    BoardRead,
    BoardRemoveResponse,
    BoardStatusUpdate,
    SaveJobRequest,
)
from app.core.database import get_session
from app.jobs.models.job import Job
from app.jobs.schemas.job_schema import JobCard
from app.jobs.services.job_service import resolve_job_id
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

router = APIRouter(prefix="/board", tags=["board"])


def _item(entry: SavedJob, job: Job) -> BoardItem:
    return BoardItem(
        job_id=entry.job_id,
        status=entry.status,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
        job=JobCard.model_validate(job),
    )


def _require_status(status: str) -> str:
    if status not in BOARD_STATUSES:
        raise HTTPException(
            status_code=422, detail=f"status must be one of {sorted(BOARD_STATUSES)}"
        )
    return status


@router.get("", response_model=BoardRead)
async def get_board(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    board = BoardRead()
    for entry, job in board_service.list_board(session, str(current_user.id)):
        getattr(board, entry.status, board.saved).append(_item(entry, job))
    return board


@router.post("/jobs", response_model=BoardItem)
async def save_job(
    body: SaveJobRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _require_status(body.status)
    job_id = resolve_job_id(session, body.job_id)
    if job_id is None:
        raise HTTPException(status_code=404, detail="Job not found")
    entry = board_service.save_job(session, str(current_user.id), job_id, body.status)
    return _item(entry, session.get(Job, job_id))


@router.patch("/jobs/{job_id}", response_model=BoardItem)
async def move_job(
    job_id: str,
    body: BoardStatusUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _require_status(body.status)
    resolved = resolve_job_id(session, job_id) or job_id
    entry = board_service.get_entry(session, str(current_user.id), resolved)
    if entry is None:
        raise HTTPException(status_code=404, detail="Job is not on the board")
    entry = board_service.set_status(session, entry, body.status)
    return _item(entry, session.get(Job, resolved))


@router.delete("/jobs/{job_id}", response_model=BoardRemoveResponse)
async def remove_job(
    job_id: str,
    delete_artifacts: bool = Query(False),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    user_id = str(current_user.id)
    resolved = resolve_job_id(session, job_id) or job_id
    entry = board_service.get_entry(session, user_id, resolved)
    if entry is None:
        raise HTTPException(status_code=404, detail="Job is not on the board")

    roadmaps, cover_letters = board_service.associations(session, user_id, resolved)
    # Build the response summaries BEFORE any deletion detaches the ORM rows.
    roadmap_summaries = [RoadmapSummary.model_validate(r) for r in roadmaps]
    cover_letter_summaries = [CoverLetterSummary.model_validate(c) for c in cover_letters]

    board_service.remove_entry(session, entry)

    if delete_artifacts:
        for r in roadmaps:
            session.delete(r)  # goals cascade via the FK
        for c in cover_letters:
            session.delete(c)
        session.commit()

    return BoardRemoveResponse(
        removed=True,
        deleted_artifacts=delete_artifacts,
        roadmaps=roadmap_summaries,
        cover_letters=cover_letter_summaries,
    )
