"""
models/job.py

SQLModel table for persisting job listings from the JSearch API.

- `id`: internal primary key, a UUID4 generated at insertion time.
- `external_id`: the provider's own id (JSearch's `job_id`), kept separate
  from our PK so listings can be de-duplicated without tying our schema
  to the upstream id format.
- Every other field from the source payload gets its own JSONB column
  (with `job_highlights` split into `qualifications`/`responsibilities`/
  `benefits`), so each stays independently queryable and tolerant of
  whatever shape (string, number, list, dict, null) the API sends.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Column, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Job(SQLModel, table=True):
    __tablename__ = "jobs"

    # Internal PK — always a fresh UUID4, independent of any upstream id.
    id: str = Field(
        default_factory=lambda:str(uuid.uuid4()),
        primary_key=True,
        nullable=False,
    )

    # The provider's id (JSearch's `job_id`). Indexed + unique so the same
    # listing isn't inserted twice, but never used as the PK itself.
    external_id: str = Field(
        index=True,
        unique=True,
        nullable=False,
        max_length=255,
    )

    # --- Employer / publisher info ---
    employer_name: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    employer_logo: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    employer_website: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_publisher: Optional[Any] = Field(default=None, sa_column=Column(JSONB))

    # --- Core job info ---
    job_title: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_description: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_employment_type: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_employment_types: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_is_remote: Optional[Any] = Field(default=None, sa_column=Column(JSONB))

    # --- Apply info ---
    job_apply_link: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_apply_is_direct: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    apply_options: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_google_link: Optional[Any] = Field(default=None, sa_column=Column(JSONB))

    # --- Dates ---
    job_posted_at: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_posted_at_timestamp: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_posted_at_datetime_utc: Optional[Any] = Field(default=None, sa_column=Column(JSONB))

    # --- Location ---
    job_location: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_city: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_state: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_country: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_latitude: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_longitude: Optional[Any] = Field(default=None, sa_column=Column(JSONB))

    # --- Benefits (raw arrays as returned by the API) ---
    job_benefits: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_benefits_strings: Optional[Any] = Field(default=None, sa_column=Column(JSONB))

    # --- Salary ---
    job_salary: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_salary_string: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_min_salary: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_max_salary: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_salary_period: Optional[Any] = Field(default=None, sa_column=Column(JSONB))

    # --- Parsed out of job_highlights ---
    qualifications: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    responsibilities: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    benefits: Optional[Any] = Field(default=None, sa_column=Column(JSONB))

    # --- Classification / misc ---
    job_onet_soc: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    job_onet_job_zone: Optional[Any] = Field(default=None, sa_column=Column(JSONB))
    employer_reviews: Optional[Any] = Field(default=None, sa_column=Column(JSONB))

    # --- Bookkeeping ---
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )