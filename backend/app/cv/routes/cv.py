import os
import tempfile
from pathlib import Path

from arq.connections import ArqRedis
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlmodel import Session

from app.core.database import get_session
from app.task_manager.deps import get_arq
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

from app.cv.schemas.cv import ResumeResponse, UploadCVResponse, EvidenceQuery, SearchHit
from app.cv.services.extractor import resume_parser
from app.cv.services.db_service import save_resume_to_db, fetch_resume_from_db
from app.cv.services.vectorstore import index_resume_sections, search_cv

router = APIRouter(prefix="/cv", tags=["cv"])

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


def _write_temp(data: bytes, suffix: str) -> str:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(data)
    finally:
        tmp.close()
    return tmp.name


@router.post("/upload-cv", response_model=UploadCVResponse)
async def upload_cv(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    arq: ArqRedis = Depends(get_arq),
):
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file format. Use PDF or DOCX.")

    data = await file.read()
    temp_path = _write_temp(data, extension)

    try:
        parsed = await resume_parser(temp_path)
        resume_id, stale_ids = save_resume_to_db(session, parsed, str(current_user.id))

        # Best-effort: embedding/indexing failure must not fail the upload.
        try:
            index_resume_sections(session, resume_id, str(current_user.id), stale_ids)
        except Exception as e:
            print(f"[CV] section indexing failed: {e}")

        # A new CV invalidates the old query set — rebuild it in the background.
        await arq.enqueue_job("regenerate_queries_for_user", str(current_user.id))

        return UploadCVResponse(
            success=True,
            message="CV uploaded, parsed, and saved successfully",
            resume_id=resume_id,
            data=parsed,
        )
    finally:
        try:
            os.unlink(temp_path)
        except OSError:
            pass


@router.get("/my-cv", response_model=ResumeResponse)
async def get_my_cv(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return fetch_resume_from_db(session, str(current_user.id))


@router.post("/search", response_model=list[SearchHit])
async def search(
    body: EvidenceQuery,
    current_user: User = Depends(get_current_user),
):
    docs = search_cv(str(current_user.id), body.query, body.k)
    return [
        SearchHit(type=doc.metadata.get("type"), content=doc.page_content)
        for doc in docs
    ]
