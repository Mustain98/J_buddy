"""Persist / read the structured CV (Resume + section tables). One CV per user."""

from fastapi import HTTPException
from sqlmodel import Session, select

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


def save_resume_to_db(
    session: Session, parsed: ResumeSchema, user_id: str
) -> tuple[str, list[str]]:
    """Upsert the user's Resume and replace all its section rows.

    Returns ``(resume_id, stale_ids)`` where ``stale_ids`` are the ids of the
    section rows that were deleted — the vector store reuses these as document
    ids so it can purge the corresponding chunks on re-upload.
    """
    stale_ids: list[str] = []
    resume = session.exec(select(Resume).where(Resume.user_id == user_id)).first()

    if resume:
        resume.name = parsed.name
        resume.email = parsed.email
        resume.phone = parsed.phone
        resume.location = parsed.location
        resume.country = parsed.country
        resume.years_of_experience = parsed.years_of_experience
        resume.raw_text = parsed.raw_text
        session.add(resume)
        # Wipe existing section rows so we can re-create them from the new parse.
        for model in _SECTION_MODELS:
            for row in session.exec(select(model).where(model.resume_id == resume.id)).all():
                stale_ids.append(row.id)
                session.delete(row)
    else:
        resume = Resume(
            user_id=user_id,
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

    resume_id = resume.id

    for skill in parsed.skills or []:
        session.add(ResumeSkill(resume_id=resume_id, skill=skill))
    for edu in parsed.education or []:
        session.add(ResumeEducation(
            resume_id=resume_id, degree=edu.degree, institution=edu.institution,
            year=edu.year, gpa=edu.gpa,
        ))
    for exp in parsed.experience or []:
        session.add(ResumeExperience(
            resume_id=resume_id, role=exp.role, organization=exp.organization,
            description=exp.description,
        ))
    for proj in parsed.projects or []:
        session.add(ResumeProject(
            resume_id=resume_id, name=proj.name, description=proj.description,
            technology=proj.technology,
        ))
    for cert in parsed.certifications or []:
        session.add(ResumeCertification(resume_id=resume_id, certification=cert))

    session.commit()
    return resume_id, stale_ids


def fetch_resume_from_db(session: Session, user_id: str) -> dict:
    resume = session.exec(select(Resume).where(Resume.user_id == user_id)).first()
    if not resume:
        raise HTTPException(status_code=404, detail="No CV found for this user")

    skills = session.exec(select(ResumeSkill).where(ResumeSkill.resume_id == resume.id)).all()
    education = session.exec(select(ResumeEducation).where(ResumeEducation.resume_id == resume.id)).all()
    experience = session.exec(select(ResumeExperience).where(ResumeExperience.resume_id == resume.id)).all()
    projects = session.exec(select(ResumeProject).where(ResumeProject.resume_id == resume.id)).all()
    certifications = session.exec(select(ResumeCertification).where(ResumeCertification.resume_id == resume.id)).all()

    return {
        "id": resume.id,
        "user_id": resume.user_id,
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
