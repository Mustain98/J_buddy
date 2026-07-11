"""
schemas/job.py

API-facing schemas for Job, kept separate from the `Job` table model in
models/job.py so the DB model can evolve (columns, indexes, storage
details) without automatically changing what the API returns.
"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class JobBase(BaseModel):
    # --- Employer / publisher info ---
    employer_name: Optional[Any] = None
    employer_logo: Optional[Any] = None
    employer_website: Optional[Any] = None
    job_publisher: Optional[Any] = None

    # --- Core job info ---
    job_title: Optional[Any] = None
    job_description: Optional[Any] = None
    job_employment_type: Optional[Any] = None
    job_employment_types: Optional[Any] = None
    job_is_remote: Optional[Any] = None

    # --- Apply info ---
    job_apply_link: Optional[Any] = None
    job_apply_is_direct: Optional[Any] = None
    apply_options: Optional[Any] = None
    job_google_link: Optional[Any] = None

    # --- Dates ---
    job_posted_at: Optional[Any] = None
    job_posted_at_timestamp: Optional[Any] = None
    job_posted_at_datetime_utc: Optional[Any] = None

    # --- Location ---
    job_location: Optional[Any] = None
    job_city: Optional[Any] = None
    job_state: Optional[Any] = None
    job_country: Optional[Any] = None
    job_latitude: Optional[Any] = None
    job_longitude: Optional[Any] = None

    # --- Benefits (raw arrays as returned by the API) ---
    job_benefits: Optional[Any] = None
    job_benefits_strings: Optional[Any] = None

    # --- Salary ---
    job_salary: Optional[Any] = None
    job_salary_string: Optional[Any] = None
    job_min_salary: Optional[Any] = None
    job_max_salary: Optional[Any] = None
    job_salary_period: Optional[Any] = None

    # --- Parsed out of job_highlights ---
    qualifications: Optional[Any] = None
    responsibilities: Optional[Any] = None
    benefits: Optional[Any] = None

    # --- Classification / misc ---
    job_onet_soc: Optional[Any] = None
    job_onet_job_zone: Optional[Any] = None
    employer_reviews: Optional[Any] = None


class JobSearchQuery(BaseModel):
    """Bundles every JSearch query parameter into one object, so routes/
    services/providers pass one schema around instead of a long list of
    individual arguments."""
    query: str
    page: int = 1
    cursor: Optional[str] = None
    # JSearch caps num_pages at 20 (~10 jobs/page). Default to the max so every fetch —
    # worker, manual endpoint, agent tool — pulls as many listings as the provider allows.
    num_pages: int = 20
    country: Optional[str] = None
    language: Optional[str] = None
    location: Optional[str] = None
    date_posted: Optional[str] = None
    work_from_home: Optional[bool] = None
    employment_types: Optional[str] = None
    job_requirements: Optional[str] = None
    radius: Optional[int] = None
    exclude_job_publishers: Optional[str] = None
    fields: Optional[str] = None


class JobCard(BaseModel):
    """Compact job subset for selectable cards (agent chat results, kanban board,
    artifact job references). Built straight off a `Job` row via `model_validate`."""
    id: str
    external_id: Optional[str] = None
    job_title: Optional[Any] = None
    employer_name: Optional[Any] = None
    employer_logo: Optional[Any] = None
    job_location: Optional[Any] = None
    job_description: Optional[Any] = None
    job_is_remote: Optional[Any] = None
    job_employment_type: Optional[Any] = None
    job_apply_link: Optional[Any] = None
    job_min_salary: Optional[Any] = None
    job_max_salary: Optional[Any] = None
    job_posted_at: Optional[Any] = None

    model_config = {"from_attributes": True}


class JobCreate(JobBase):
    """Shape used internally when building a Job from a raw JSearch record."""
    external_id: str


class JobRead(JobBase):
    """Shape returned to API callers."""
    id: str
    external_id: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}  # lets JobRead.model_validate(job_orm_instance) work