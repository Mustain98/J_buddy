"""Cover-letter management endpoints: list/read a persisted cover letter and edit its fields.

Cover letters are produced inside a chat turn (the draft_cover_letter tool); these routes let
the frontend read them back and let the user hand-edit recipient/subject/body. All routes are
auth'd and ownership-checked.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.agent.schemas.agent_schema import (
    CoverLetterRead,
    CoverLetterSummary,
    CoverLetterUpdate,
)
from app.agent.services import cover_letter_service
from app.core.database import get_session
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/cover-letters", response_model=list[CoverLetterSummary])
async def list_cover_letters(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return cover_letter_service.list_cover_letters(session, str(current_user.id))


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
