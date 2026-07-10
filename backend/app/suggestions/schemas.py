from typing import Any, Optional

from pydantic import BaseModel


class SuggestionItem(BaseModel):
    job_id: str
    fit: Optional[int] = None
    reason: Optional[str] = None
    matched: list[str] = []
    job: dict[str, Any]


class SuggestionBatch(BaseModel):
    status: str  # "ok" | "building" | "no_cv" | "refreshing"
    page: int = 1
    count: int = 0          # items in this page
    total: int = 0          # items in the whole pool
    total_pages: int = 0
    has_next: bool = False
    jobs: list[SuggestionItem] = []
