from sqlmodel import SQLModel, Field
from datetime import datetime, timezone
from typing import Optional
import uuid


def _uuid() -> str:
    return str(uuid.uuid4())


class Resume(SQLModel, table=True):
    __tablename__ = "resumes"

    id: str = Field(primary_key=True, default_factory=_uuid)
    user_id: str = Field(foreign_key="users.id", index=True, unique=True)

    name: Optional[str] = Field(default=None)
    email: Optional[str] = Field(default=None)
    phone: Optional[str] = Field(default=None)
    location: Optional[str] = Field(default=None)
    country: Optional[str] = Field(default=None)
    years_of_experience: Optional[int] = Field(default=None)
    raw_text: Optional[str] = Field(default=None)

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ResumeSkill(SQLModel, table=True):
    __tablename__ = "resume_skills"

    id: str = Field(primary_key=True, default_factory=_uuid)
    resume_id: str = Field(foreign_key="resumes.id", index=True)
    skill: str


class ResumeEducation(SQLModel, table=True):
    __tablename__ = "resume_education"

    id: str = Field(primary_key=True, default_factory=_uuid)
    resume_id: str = Field(foreign_key="resumes.id", index=True)
    degree: Optional[str] = Field(default=None)
    institution: Optional[str] = Field(default=None)
    year: Optional[str] = Field(default=None)
    gpa: Optional[str] = Field(default=None)


class ResumeExperience(SQLModel, table=True):
    __tablename__ = "resume_experience"

    id: str = Field(primary_key=True, default_factory=_uuid)
    resume_id: str = Field(foreign_key="resumes.id", index=True)
    role: Optional[str] = Field(default=None)
    organization: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)


class ResumeProject(SQLModel, table=True):
    __tablename__ = "resume_projects"

    id: str = Field(primary_key=True, default_factory=_uuid)
    resume_id: str = Field(foreign_key="resumes.id", index=True)
    name: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    technology: Optional[str] = Field(default=None)


class ResumeCertification(SQLModel, table=True):
    __tablename__ = "resume_certifications"

    id: str = Field(primary_key=True, default_factory=_uuid)
    resume_id: str = Field(foreign_key="resumes.id", index=True)
    certification: str
