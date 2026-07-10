"""Link jobs to the queries that surfaced them, record queries the user typed themselves,
and decide when to regenerate the AI set."""

from sqlalchemy import func
from sqlmodel import Session, select

from app.query_manager.models.query import Query, QueryJobTrace, SOURCE_USER, utcnow

# Once the user's own searches dominate their query set, the AI queries are stale —
# regenerate them with the searches folded in as an intent signal.
_REGEN_THRESHOLD = 0.5
_REGEN_MIN_QUERIES = 4  # don't regenerate off a single search


def write_traces(session: Session, query_id: str, job_ids: list[str]) -> int:
    """Link a query to the jobs it surfaced. Idempotent — skips pairs already recorded."""
    created = 0
    for job_id in job_ids:
        existing = session.exec(
            select(QueryJobTrace).where(
                QueryJobTrace.query_id == query_id,
                QueryJobTrace.job_id == job_id,
            )
        ).first()
        if existing:
            continue
        session.add(QueryJobTrace(query_id=query_id, job_id=job_id))
        created += 1

    session.commit()
    return created


def save_searched_query(
    session: Session, param_query: str, user_id: str
) -> tuple[Query, bool]:
    """Record a query the user typed. Reuses the row if this text is already stored.

    Returns ``(query, changed)`` where ``changed`` is True when a row was created or
    promoted from AI to user intent — i.e. the query set meaningfully changed and the
    suggestion pool should be invalidated. A plain repeat search reports ``False``.
    """
    text = param_query.strip()
    query = session.exec(
        select(Query).where(Query.user_id == user_id, Query.query == text)
    ).first()

    if query:
        # They explicitly searched this — promote an AI suggestion to user intent.
        changed = query.source != SOURCE_USER
        query.source = SOURCE_USER
        query.priority = 5
        query.reason = "user searched"
        query.updated_at = utcnow()
    else:
        changed = True
        query = Query(
            query=text,
            user_id=user_id,
            priority=5,
            source=SOURCE_USER,
            reason="user searched",
        )
        session.add(query)

    session.commit()
    session.refresh(query)
    return query, changed


def user_searched_ratio(session: Session, user_id: str) -> tuple[int, float]:
    """(total queries, fraction the user typed themselves)."""
    total = session.exec(
        select(func.count()).select_from(Query).where(Query.user_id == user_id)
    ).one()
    if not total:
        return 0, 0.0

    searched = session.exec(
        select(func.count())
        .select_from(Query)
        .where(Query.user_id == user_id, Query.source == SOURCE_USER)
    ).one()
    return total, searched / total


def should_regenerate(session: Session, user_id: str) -> bool:
    total, ratio = user_searched_ratio(session, user_id)
    return total >= _REGEN_MIN_QUERIES and ratio > _REGEN_THRESHOLD
