from arq.connections import ArqRedis
from fastapi import APIRouter, Depends, Query

from app.suggestions.pool import DEFAULT_LIMIT, REFILL_THRESHOLD, pool_exists, take_batch
from app.suggestions.schemas import SuggestionBatch
from app.task_manager.deps import get_arq
from app.user.auth.dependencies import get_current_user
from app.user.models.user import User

router = APIRouter(prefix="/suggestions", tags=["suggestions"])


@router.get("", response_model=SuggestionBatch)
async def get_suggestions(
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    arq: ArqRedis = Depends(get_arq),
):
    uid = str(current_user.id)

    # Cold / invalidated pool: build in the background, tell the client to retry.
    if not await pool_exists(arq, uid):
        await arq.enqueue_job("build_suggestion_pool", uid, _job_id=f"build:{uid}")
        return SuggestionBatch(status="building", jobs=[])

    items, remaining = await take_batch(arq, uid, limit)

    # Sliding window: refill (recollect + rebuild) once the pool runs low.
    if remaining < REFILL_THRESHOLD:
        await arq.enqueue_job("refill_suggestion_pool", uid, _job_id=f"refill:{uid}")

    return SuggestionBatch(status="ok", jobs=items)
