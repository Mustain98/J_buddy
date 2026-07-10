"""Cover-letter persistence: one evolving draft per conversation, updated in place on
refinement and editable via the PATCH endpoint.
"""

from sqlmodel import Session, desc, select

from app.agent.models.cover_letter import CoverLetter, utcnow
from app.agent.schemas.agent_schema import (
    CoverLetterDraft,
    CoverLetterRead,
    CoverLetterUpdate,
)


def upsert_cover_letter(
    session: Session,
    user_id: str,
    conversation_id: str | None,
    job_id: str | None,
    draft: CoverLetterDraft,
) -> CoverLetter:
    existing = None
    if conversation_id:
        existing = session.exec(
            select(CoverLetter)
            .where(
                CoverLetter.conversation_id == conversation_id,
                CoverLetter.user_id == user_id,
            )
            .order_by(desc(CoverLetter.updated_at))
        ).first()

    if existing is None:
        cover = CoverLetter(
            user_id=user_id,
            conversation_id=conversation_id,
            job_id=job_id,
            recipient=draft.recipient or "Hiring Manager",
            subject=draft.subject,
            body=draft.body or "",
        )
        session.add(cover)
        session.commit()
        session.refresh(cover)
        return cover

    existing.recipient = draft.recipient or existing.recipient
    existing.subject = draft.subject
    existing.body = draft.body or ""
    if job_id:
        existing.job_id = job_id
    existing.updated_at = utcnow()
    session.add(existing)
    session.commit()
    session.refresh(existing)
    return existing


def get_cover_letter_read(session: Session, cover_letter_id: str) -> CoverLetterRead | None:
    cover = session.get(CoverLetter, cover_letter_id)
    if cover is None:
        return None
    return CoverLetterRead(
        id=cover.id, recipient=cover.recipient, subject=cover.subject, body=cover.body
    )


def list_cover_letters(session: Session, user_id: str) -> list[CoverLetter]:
    return session.exec(
        select(CoverLetter)
        .where(CoverLetter.user_id == user_id)
        .order_by(desc(CoverLetter.updated_at))
    ).all()


def get_owned_cover_letter(
    session: Session, user_id: str, cover_letter_id: str
) -> CoverLetter | None:
    cover = session.get(CoverLetter, cover_letter_id)
    if cover is None or cover.user_id != user_id:
        return None
    return cover


def update_cover_letter(
    session: Session, cover: CoverLetter, patch: CoverLetterUpdate
) -> CoverLetter:
    if patch.recipient is not None:
        cover.recipient = patch.recipient
    if patch.subject is not None:
        cover.subject = patch.subject
    if patch.body is not None:
        cover.body = patch.body
    cover.updated_at = utcnow()
    session.add(cover)
    session.commit()
    session.refresh(cover)
    return cover
