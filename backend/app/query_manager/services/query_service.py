from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import Session,select,delete
from app.core.llm import get_chat
from app.cv.models.cv import Resume
from app.query_manager.models.query import Query,SOURCE_AI,SOURCE_USER
from app.cv.services.db_service import fetch_resume_from_db
from app.query_manager.schemas.query_schema import GeneratedQueries

SYSTEM_PROMPT = (
    "You are a job-search strategist. Given a candidate's CV, produce 3 to 6 concrete "
    "job search queries suitable for a job board API. Each query should read like "
    "'<role> <key skill> in <city>'. Set priority 1 for the strongest fit and increase "
    "the number for weaker fits. Ground every 'reason' in evidence from the CV. Do not "
    "invent skills, roles, or locations that are not present in the CV."
)

_REASON_MAX = 300

def _cv_summary(resume: dict) -> str:
    """Flatten the stored CV into the prompt text the LLM reasons over."""
    parts = [
        f"Location: {resume.get('location') or resume.get('country') or 'unknown'}",
        f"Years of experience: {resume.get('years_of_experience') or 'unknown'}",
        "Skills: " + ", ".join(resume.get("skills") or []),
    ]

    roles = [
        " at ".join(p for p in (e.get("role"), e.get("organization")) if p)
        for e in resume.get("experience") or []
    ]
    roles = [r for r in roles if r]
    if roles:
        parts.append("Experience: " + "; ".join(roles))

    projects = [
        f"{p['name']} ({p['technology']})" if p.get("technology") else p["name"]
        for p in resume.get("projects") or []
        if p.get("name")
    ]
    if projects:
        parts.append("Projects: " + "; ".join(projects))

    return "\n".join(parts)

async def generate_queries_with_llm(
    resume: dict, user_queries: list[str] | None = None
) -> GeneratedQueries:
    content = f"CV:\n{_cv_summary(resume)}"
    if user_queries:
        content += (
            "\n\nThe candidate has manually searched for the queries below. Treat these "
            "as a strong signal of intent: bias your generated queries toward these "
            "roles, skills, and locations even where the CV is thin on them. Still do "
            "not invent skills the CV does not support.\n"
            + "\n".join(f"- {q}" for q in user_queries)
        )

    model = get_chat().with_structured_output(GeneratedQueries)
    try:
        return await model.ainvoke(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": content},
            ]
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM query generation failed: {e}")


def save_queries(session: Session, user_id: str, generated: GeneratedQueries) -> list[Query]:
    # The LLM can emit the same text twice; uq_user_query would reject the second insert.
    seen: set[str] = set()
    rows: list[Query] = []
    for g in generated.queries:
        text = (g.query or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        rows.append(
            Query(
                user_id=user_id,
                query=text,
                priority=g.priority,
                source=SOURCE_AI,
                reason=(g.reason or "ai generated")[:_REASON_MAX],
            )
        )

    for row in rows:
        session.add(row)
    session.commit()
    for row in rows:
        session.refresh(row)
    return rows

def needs_queries(session: Session, user_id: str) -> bool:
    """True when the user has a CV but no queries — nothing would ever fetch them jobs."""
    has_resume = session.exec(
        select(Resume.id).where(Resume.user_id == user_id)
    ).first() is not None
    if not has_resume:
        return False

    total = session.exec(
        select(func.count()).select_from(Query).where(Query.user_id == user_id)
    ).one()
    return total == 0


def delete_previous_queries(session: Session, user_id: str) -> None:
    """Queue deletion of this user's prior queries. Traces cascade. Caller commits."""
    session.exec(delete(Query).where(Query.user_id == user_id))


async def regenerate_queries(session: Session, user_id: str) -> list[Query]:
    """Rebuild the AI query set, folding in whatever the user has searched for."""
    resume = fetch_resume_from_db(session, user_id)  # raises 404 if no CV

    # Read the signal before deleting — delete_previous_queries wipes these rows.
    user_queries = session.exec(
        select(Query.query).where(
            Query.user_id == user_id, Query.source == SOURCE_USER
        )
    ).all()

    generated = await generate_queries_with_llm(resume, user_queries=list(user_queries))
    delete_previous_queries(session=session, user_id=user_id)
    return save_queries(session, user_id, generated)
