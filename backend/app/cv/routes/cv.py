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

from app.cv.schemas.cv import (
    CVListItem,
    DownloadUrlResponse,
    EvidenceQuery,
    ResumeResponse,
    SearchHit,
    UploadCVResponse,
)
from app.cv.services import storage
from app.cv.services.extractor import resume_parser
from app.cv.services.db_service import (
    create_resume,
    delete_resume,
    fetch_resume_by_id,
    fetch_resume_from_db,
    list_resumes,
    set_current_resume,
)
from app.cv.services.vectorstore import (
    delete_resume_chunks,
    index_resume_sections,
    search_cv,
)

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

        # Keep the original file — parse succeeded, so it's worth storing. Storage
        # failure aborts before any DB row exists.
        try:
            storage_key = storage.upload_cv_file(
                str(current_user.id),
                file.filename or f"cv{extension}",
                data,
                file.content_type or "application/octet-stream",
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Could not store the CV file: {e}")

        # Each upload is a NEW resume and becomes the user's current CV.
        resume_id = create_resume(
            session,
            parsed,
            str(current_user.id),
            storage_key=storage_key,
            original_filename=file.filename,
            content_type=file.content_type,
            file_size=len(data),
        )

        # Best-effort: embedding/indexing failure must not fail the upload.
        try:
            index_resume_sections(session, resume_id, str(current_user.id), [])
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
    """The user's CURRENT CV, parsed."""
    return fetch_resume_from_db(session, str(current_user.id))


@router.get("/list", response_model=list[CVListItem])
async def list_cvs(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return list_resumes(session, str(current_user.id))


@router.post("/{resume_id}/select", response_model=CVListItem)
async def select_cv(
    resume_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    arq: ArqRedis = Depends(get_arq),
):
    """Make this CV the current one. Search/agent grounding switches instantly (all
    resumes stay indexed); the suggestion query set is rebuilt in the background."""
    resume = fetch_resume_by_id(session, str(current_user.id), resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="CV not found")
    if not resume.is_current:
        set_current_resume(session, str(current_user.id), resume)
        await arq.enqueue_job("regenerate_queries_for_user", str(current_user.id))
    return resume


@router.delete("/{resume_id}", status_code=204)
async def delete_cv(
    resume_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    arq: ArqRedis = Depends(get_arq),
):
    resume = fetch_resume_by_id(session, str(current_user.id), resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="CV not found")

    was_current = resume.is_current
    storage_key = resume.storage_key
    chunk_ids = delete_resume(session, resume)

    # Best-effort cleanup: vector chunks + the stored file.
    try:
        delete_resume_chunks(chunk_ids)
    except Exception as e:
        print(f"[CV] chunk cleanup failed: {e}")
    if storage_key:
        storage.delete_cv_file(storage_key)

    if was_current:
        await arq.enqueue_job("regenerate_queries_for_user", str(current_user.id))


@router.get("/{resume_id}/download", response_model=DownloadUrlResponse)
async def download_cv(
    resume_id: str,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Short-lived signed URL for the original uploaded file."""
    resume = fetch_resume_by_id(session, str(current_user.id), resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="CV not found")
    if not resume.storage_key:
        raise HTTPException(status_code=404, detail="No stored file for this CV")
    return DownloadUrlResponse(url=storage.create_download_url(resume.storage_key))


@router.post("/search", response_model=list[SearchHit])
async def search(
    body: EvidenceQuery,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    docs = search_cv(session, str(current_user.id), body.query, body.k)
    return [
        SearchHit(type=doc.metadata.get("type"), content=doc.page_content)
        for doc in docs
    ]
