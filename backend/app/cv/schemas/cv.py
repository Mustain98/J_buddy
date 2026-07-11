from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class Education(BaseModel):
    degree: Optional[str] = None
    institution: Optional[str] = None
    year: Optional[str] = None
    gpa: Optional[str] = None


class Experience(BaseModel):
    role: Optional[str] = None
    organization: Optional[str] = None
    description: Optional[str] = None


class Project(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    technology: Optional[str] = None


class ResumeSchema(BaseModel):
    """Structured CV — the target of the LLM `with_structured_output` parse."""

    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    country: Optional[str] = None

    skills: List[str] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    experience: List[Experience] = Field(default_factory=list)
    projects: List[Project] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)

    years_of_experience: Optional[int] = None
    raw_text: Optional[str] = None


class ResumeResponse(BaseModel):
    id: str
    user_id: str
    is_current: bool = False
    original_filename: Optional[str] = None
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    country: Optional[str] = None
    years_of_experience: Optional[int] = None
    raw_text: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    experience: List[Experience] = Field(default_factory=list)
    projects: List[Project] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class UploadCVResponse(BaseModel):
    success: bool
    message: str
    resume_id: str
    data: ResumeSchema


class CVListItem(BaseModel):
    """Row for the CV manager list — file metadata, not the parsed content."""
    id: str
    original_filename: Optional[str] = None
    content_type: Optional[str] = None
    file_size: Optional[int] = None
    is_current: bool = False
    name: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class DownloadUrlResponse(BaseModel):
    url: str


class EvidenceQuery(BaseModel):
    query: str
    k: int = 5


class SearchHit(BaseModel):
    type: Optional[str] = None
    content: str
