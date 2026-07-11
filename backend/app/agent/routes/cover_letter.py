"""Cover-letter endpoints: list/read persisted letters, generate one directly from a job
(no chat), edit fields, and delete.

Letters also come out of chat turns (the draft_cover_letter tool). All routes are auth'd
and ownership-checked.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.agent.schemas.agent_schema import (
    CoverLetterGenerateRequest,
    CoverLetterRead,
    CoverLetterSummary,
    CoverLetterUpdate,
)
from app.agent.services import artifacts, cover_letter_service
from app.board import service as board_service
from app.core.database import get_session
from app.jobs.services.job_service import resolve_job_id
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/cover-letters", response_model=list[CoverLetterSummary])
async def list_cover_letters(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return cover_letter_service.list_cover_letter_summaries(session, str(current_user.id))


@router.post("/cover-letters/generate", response_model=CoverLetterRead)
async def generate_cover_letter(
    body: CoverLetterGenerateRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Generate (or regenerate, updating in place) a cover letter for a job without going
    through chat. The job lands on the kanban board — drafting a letter is a commitment."""
    user_id = str(current_user.id)
    job_id = resolve_job_id(session, body.job_id)
    if job_id is None:
        raise HTTPException(status_code=404, detail="Job not found")

    draft = await artifacts.draft_cover_letter(
        session, user_id, job_id=job_id, adjustments=body.adjustments
    )
    cover = cover_letter_service.upsert_cover_letter(session, user_id, None, job_id, draft)
    board_service.ensure_saved(session, user_id, job_id)
    return cover_letter_service.get_cover_letter_read(session, cover.id)


@router.get("/cover-letters/{cover_letter_id}", response_model=CoverLetterRead)
async def get_cover_letter(
    cover_letter_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    owned = cover_letter_service.get_owned_cover_letter(
        session, str(current_user.id), cover_letter_id
    )
    if owned is None:
        raise HTTPException(status_code=404, detail="Cover letter not found")
    return cover_letter_service.get_cover_letter_read(session, cover_letter_id)


@router.patch("/cover-letters/{cover_letter_id}", response_model=CoverLetterRead)
async def patch_cover_letter(
    cover_letter_id: str,
    body: CoverLetterUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    owned = cover_letter_service.get_owned_cover_letter(
        session, str(current_user.id), cover_letter_id
    )
    if owned is None:
        raise HTTPException(status_code=404, detail="Cover letter not found")
    updated = cover_letter_service.update_cover_letter(session, owned, body)
    return cover_letter_service.get_cover_letter_read(session, updated.id)


@router.delete("/cover-letters/{cover_letter_id}", status_code=204)
async def delete_cover_letter(
    cover_letter_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    owned = cover_letter_service.get_owned_cover_letter(
        session, str(current_user.id), cover_letter_id
    )
    if owned is None:
        raise HTTPException(status_code=404, detail="Cover letter not found")
    cover_letter_service.delete_cover_letter(session, owned)
