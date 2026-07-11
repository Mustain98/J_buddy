"""Original CV files in Supabase Storage.

The parsed/structured CV lives in Postgres; this module keeps the file the user actually
uploaded (PDF/DOCX) so it can be re-downloaded later. The bucket (settings.SUPABASE_CV_BUCKET)
must exist and be PRIVATE — downloads go through short-lived signed URLs, uploads/deletes
use the service-role key server-side.
"""

from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from supabase import Client, create_client

from app.core.config import settings


@lru_cache
def _get_client() -> Client:
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_KEY:
        raise HTTPException(
            status_code=503,
            detail="File storage is not configured (SUPABASE_URL / SUPABASE_SERVICE_KEY)",
        )
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_KEY)


def _bucket():
    return _get_client().storage.from_(settings.SUPABASE_CV_BUCKET)


def upload_cv_file(user_id: str, filename: str, data: bytes, content_type: str) -> str:
    """Store the original file under the user's prefix; returns the storage key."""
    suffix = Path(filename or "").suffix.lower()
    storage_key = f"{user_id}/{uuid4().hex}{suffix}"
    _bucket().upload(storage_key, data, {"content-type": content_type})
    return storage_key


def delete_cv_file(storage_key: str) -> None:
    """Best-effort removal — a stray bucket object must never fail the API call."""
    try:
        _bucket().remove([storage_key])
    except Exception as e:
        print(f"[CV] storage delete failed for {storage_key}: {e}")


def create_download_url(storage_key: str, expires_in: int = 3600) -> str:
    res = _bucket().create_signed_url(storage_key, expires_in)
    url = res.get("signedURL") or res.get("signedUrl") if isinstance(res, dict) else None
    if not url:
        raise HTTPException(status_code=502, detail="Could not create download link")
    return url
