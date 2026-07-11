"""Persist / read structured CVs (Resume + section tables).

A user can keep several resumes; exactly one is `is_current` — the one every consumer
(agent context, artifacts, suggestions, query generation) reads via `fetch_resume_from_db`.
Uploading creates a new row and makes it current; selecting flips the flag; deleting the
current one promotes the most recent remaining resume.
"""

from fastapi import HTTPException
from sqlmodel import Session, desc, select

from app.cv.models.cv import (
    Resume,
    ResumeSkill,
    ResumeEducation,
    ResumeExperience,
    ResumeProject,
    ResumeCertification,
)
from app.cv.schemas.cv import ResumeSchema

_SECTION_MODELS = (
    ResumeSkill,
    ResumeEducation,
    ResumeExperience,
    ResumeProject,
    ResumeCertification,
)


def create_resume(
    session: Session,
    parsed: ResumeSchema,
    user_id: str,
    *,
    storage_key: str | None = None,
    original_filename: str | None = None,
    content_type: str | None = None,
    file_size: int | None = None,
) -> str:
    """Insert a new Resume (plus section rows) and make it the user's current CV."""
    _clear_current(session, user_id)

    resume = Resume(
        user_id=user_id,
        is_current=True,
        storage_key=storage_key,
        original_filename=original_filename,
        content_type=content_type,
        file_size=file_size,
        name=parsed.name,
        email=parsed.email,
        phone=parsed.phone,
        location=parsed.location,
        country=parsed.country,
        years_of_experience=parsed.years_of_experience,
        raw_text=parsed.raw_text,
    )
    session.add(resume)
    session.flush()  # populate resume.id

    for skill in parsed.skills or []:
        session.add(ResumeSkill(resume_id=resume.id, skill=skill))
    for edu in parsed.education or []:
        session.add(ResumeEducation(
            resume_id=resume.id, degree=edu.degree, institution=edu.institution,
            year=edu.year, gpa=edu.gpa,
        ))
    for exp in parsed.experience or []:
        session.add(ResumeExperience(
            resume_id=resume.id, role=exp.role, organization=exp.organization,
            description=exp.description,
        ))
    for proj in parsed.projects or []:
        session.add(ResumeProject(
            resume_id=resume.id, name=proj.name, description=proj.description,
            technology=proj.technology,
        ))
    for cert in parsed.certifications or []:
        session.add(ResumeCertification(resume_id=resume.id, certification=cert))

    session.commit()
    return resume.id


def _clear_current(session: Session, user_id: str) -> None:
    for row in session.exec(
        select(Resume).where(Resume.user_id == user_id, Resume.is_current == True)  # noqa: E712
    ).all():
        row.is_current = False
        session.add(row)


def get_current_resume(session: Session, user_id: str) -> Resume | None:
    """The user's active resume; falls back to the most recent (pre-migration rows)."""
    resume = session.exec(
        select(Resume).where(Resume.user_id == user_id, Resume.is_current == True)  # noqa: E712
    ).first()
    if resume is None:
        resume = session.exec(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(desc(Resume.created_at))
        ).first()
    return resume


def fetch_resume_from_db(session: Session, user_id: str) -> dict:
    resume = get_current_resume(session, user_id)
    if not resume:
        raise HTTPException(status_code=404, detail="No CV found for this user")
    return _resume_to_dict(session, resume)


def _resume_to_dict(session: Session, resume: Resume) -> dict:
    skills = session.exec(select(ResumeSkill).where(ResumeSkill.resume_id == resume.id)).all()
    education = session.exec(select(ResumeEducation).where(ResumeEducation.resume_id == resume.id)).all()
    experience = session.exec(select(ResumeExperience).where(ResumeExperience.resume_id == resume.id)).all()
    projects = session.exec(select(ResumeProject).where(ResumeProject.resume_id == resume.id)).all()
    certifications = session.exec(select(ResumeCertification).where(ResumeCertification.resume_id == resume.id)).all()

    return {
        "id": resume.id,
        "user_id": resume.user_id,
        "is_current": resume.is_current,
        "original_filename": resume.original_filename,
        "name": resume.name,
        "email": resume.email,
        "phone": resume.phone,
        "location": resume.location,
        "country": resume.country,
        "years_of_experience": resume.years_of_experience,
        "raw_text": resume.raw_text,
        "skills": [s.skill for s in skills],
        "education": [
            {"degree": e.degree, "institution": e.institution, "year": e.year, "gpa": e.gpa}
            for e in education
        ],
        "experience": [
            {"role": x.role, "organization": x.organization, "description": x.description}
            for x in experience
        ],
        "projects": [
            {"name": p.name, "description": p.description, "technology": p.technology}
            for p in projects
        ],
        "certifications": [c.certification for c in certifications],
        "created_at": resume.created_at,
        "updated_at": resume.updated_at,
    }


def fetch_resume_by_id(session: Session, user_id: str, resume_id: str) -> Resume | None:
    """Ownership-checked lookup (None when missing or another user's)."""
    resume = session.get(Resume, resume_id)
    if resume is None or resume.user_id != user_id:
        return None
    return resume


def list_resumes(session: Session, user_id: str) -> list[Resume]:
    return session.exec(
        select(Resume).where(Resume.user_id == user_id).order_by(desc(Resume.created_at))
    ).all()


def set_current_resume(session: Session, user_id: str, resume: Resume) -> Resume:
    _clear_current(session, user_id)
    resume.is_current = True
    session.add(resume)
    session.commit()
    session.refresh(resume)
    return resume


def delete_resume(session: Session, resume: Resume) -> list[str]:
    """Delete a resume + its section rows.

    Returns the ids of the deleted section rows plus the grouped-skills chunk id —
    the vector store uses these as document ids, so the caller can purge the chunks.
    If the deleted resume was current, the most recent remaining one is promoted.
    """
    was_current = resume.is_current
    user_id = resume.user_id

    chunk_ids: list[str] = [f"{resume.id}:skills"]
    for model in _SECTION_MODELS:
        for row in session.exec(select(model).where(model.resume_id == resume.id)).all():
            chunk_ids.append(row.id)
            session.delete(row)
    session.delete(resume)
    session.commit()

    if was_current:
        remaining = session.exec(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(desc(Resume.created_at))
        ).first()
        if remaining is not None:
            remaining.is_current = True
            session.add(remaining)
            session.commit()

    return chunk_ids
