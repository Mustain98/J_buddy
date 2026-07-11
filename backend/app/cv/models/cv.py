from sqlmodel import SQLModel, Field
from datetime import datetime, timezone
from typing import Optional
import uuid


def _uuid() -> str:
    return str(uuid.uuid4())


class Resume(SQLModel, table=True):
    """A user can keep several CVs; exactly one is `is_current` (enforced in the service,
    plus a partial unique index). The original file lives in Supabase Storage under
    `storage_key`. NOTE: multi-CV shipped after this table did; create_all never ALTERs,
    so existing DBs need the manual migration:
      ALTER TABLE resumes DROP CONSTRAINT IF EXISTS resumes_user_id_key;
      DROP INDEX IF EXISTS ix_resumes_user_id;
      CREATE INDEX IF NOT EXISTS ix_resumes_user_id ON resumes (user_id);
      ALTER TABLE resumes ADD COLUMN IF NOT EXISTS is_current BOOLEAN NOT NULL DEFAULT FALSE;
      ALTER TABLE resumes ADD COLUMN IF NOT EXISTS storage_key VARCHAR;
      ALTER TABLE resumes ADD COLUMN IF NOT EXISTS original_filename VARCHAR;
      ALTER TABLE resumes ADD COLUMN IF NOT EXISTS content_type VARCHAR;
      ALTER TABLE resumes ADD COLUMN IF NOT EXISTS file_size INTEGER;
      UPDATE resumes SET is_current = TRUE;
      CREATE UNIQUE INDEX IF NOT EXISTS uq_resumes_one_current_per_user
        ON resumes (user_id) WHERE is_current;
    """

    __tablename__ = "resumes"

    id: str = Field(primary_key=True, default_factory=_uuid)
    user_id: str = Field(foreign_key="users.id", index=True)

    is_current: bool = Field(default=False, index=True)
    storage_key: Optional[str] = Field(default=None)
    original_filename: Optional[str] = Field(default=None)
    content_type: Optional[str] = Field(default=None)
    file_size: Optional[int] = Field(default=None)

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
