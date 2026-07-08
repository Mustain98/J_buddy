from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.core.database import get_session
from app.jobs.schemas.job_schema import JobRead, JobSearchQuery
from app.jobs.services.job_service import getjobs as get_jobs

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/get_live_jobs", response_model=list[JobRead])
def getjobs(
    params:JobSearchQuery,
    session: Session = Depends(get_session),
):
    return get_jobs(session=session, params=params)
