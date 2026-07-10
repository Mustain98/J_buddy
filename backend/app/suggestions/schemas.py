from typing import Any, Optional

from pydantic import BaseModel


class SuggestionItem(BaseModel):
    job_id: str
    fit: Optional[int] = None
    reason: Optional[str] = None
    matched: list[str] = []
    job: dict[str, Any]


class SuggestionBatch(BaseModel):
    status: str  # "ok" | "building"
    jobs: list[SuggestionItem] = []
