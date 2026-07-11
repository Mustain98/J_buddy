"""Agent tools: JSON schemas passed to `bind_tools`, plus a dispatcher that runs them.

We execute tools ourselves (rather than letting LangChain auto-run them) so each call gets
the authenticated `session`/`user_id`/`arq` via `ToolContext` — the model only ever supplies
the semantic arguments. Retrieval tools return job cards (surfaced in the response); the
gap/roadmap/cover-letter tools return structured artifacts.
"""

import asyncio
from dataclasses import dataclass, field
from typing import Any, Optional

from arq.connections import ArqRedis
from fastapi import HTTPException
from sqlmodel import Session

from app.agent.schemas.agent_schema import JobCard
from app.agent.services import artifacts, cover_letter_service, roadmap_service
from app.board import service as board_service
from app.jobs.models.job import Job
from app.jobs.schemas.job_schema import JobSearchQuery
from app.jobs.services.job_query_service import save_searched_query, should_regenerate, write_traces
from app.jobs.services.job_service import getjobs, resolve_job_id
from app.jobs.services.vectorstore import get_job_store
from app.suggestions.pool import invalidate_pool
from app.suggestions.service import score_job_for_user

MAX_LIVE_JOBS = 10


@dataclass
class ToolContext:
    session: Session
    user_id: str
    arq: ArqRedis
    job_id: Optional[str] = None  # the selected job for this conversation, if any
    conversation_id: Optional[str] = None  # thread the artifact tools upsert against
    # Prior artifact of a given type (for revision), supplied by the agent loop.
    latest_artifact: Any = None  # callable(type_str) -> dict | None


@dataclass
class ToolResult:
    content: str  # fed back to the model as the tool message
    artifact: Optional[dict] = None
    jobs: list[dict] = field(default_factory=list)


# ── tool schemas (OpenAI function-calling format; accepted by ChatGroq.bind_tools) ──

TOOL_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "search_live_jobs",
            "description": "Search live job listings from the job board. Use when the user asks to find/search jobs (e.g. 'find me an ML intern in Dhaka'). Do NOT use this tool to search for a specific Job ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Role + key skills, e.g. 'machine learning intern'"},
                    "location": {"type": "string", "description": "City/country, e.g. 'Dhaka'"},
                    "remote": {"type": "boolean", "description": "Only remote roles"},
                    "employment_types": {"type": "string", "description": "e.g. 'FULLTIME', 'INTERN', 'PARTTIME'"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_saved_jobs",
            "description": "Semantic search over jobs already seen/stored for this user. Use for 'jobs like these' or to recall a previously discussed job without a live API call.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "k": {"type": "integer", "description": "How many to return (default 5)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_job_details",
            "description": "Fetch a specific stored job's full details plus this user's fit score. Use to ground answers about a particular job.",
            "parameters": {
                "type": "object",
                "properties": {"job_id": {"type": "string"}},
                "required": ["job_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_fit_score",
            "description": "Get this user's numeric fit score (0-100) for a job, plus a short reason and the matched terms. Lighter than get_job_details. Use for 'what's my fit for this job?'.",
            "parameters": {
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "description": "Defaults to the selected job if omitted"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_gap",
            "description": "Compare the user's CV against a job and report matched vs missing skills. Use for 'what do I lack for this job'. Only call this after the user has confirmed the details (which job) in this conversation; on their first request, reply asking for confirmation instead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "description": "Defaults to the selected job if omitted"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_roadmap",
            "description": "Build a preparation roadmap of skills to learn (excluding skills already on the CV) for a target role or job. Use for 'build me a roadmap'. Only call this after the user has confirmed the details (target role, job, focus) in this conversation; on their first request, reply asking for confirmation instead. Revisions of an existing roadmap don't need re-confirmation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "target_role": {"type": "string", "description": "e.g. 'AI Engineer'"},
                    "job_id": {"type": "string", "description": "Optional job to ground the roadmap; defaults to selected job"},
                    "adjustments": {"type": "string", "description": "Revision instructions if refining an earlier roadmap"},
                },
                "required": ["target_role"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "draft_cover_letter",
            "description": "Draft a cover letter for a job, claiming only CV-supported experience. Use for 'draft a cover letter'. Only call this after the user has confirmed the details (job, tone) in this conversation; on their first request, reply asking for confirmation instead. Revisions of an existing draft don't need re-confirmation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "description": "Defaults to the selected job if omitted"},
                    "adjustments": {"type": "string", "description": "Revision instructions if refining an earlier draft"},
                },
            },
        },
    },
]


# ── helpers ──────────────────────────────────────────────────────────────────

# Accepts the internal UUID or the provider's external_id; canonical impl lives in the
# jobs service so the direct-generation endpoints and board share it.
_resolve_job_id = resolve_job_id


def _auto_save(ctx: ToolContext, job_id: str | None) -> None:
    """Generating an artifact for a job is a commitment — put it on the kanban board.
    Best-effort: board bookkeeping must never break a chat turn. (Viewing details /
    fit / gap does NOT save.)"""
    if not job_id:
        return
    try:
        board_service.ensure_saved(ctx.session, ctx.user_id, job_id)
    except Exception:
        pass

def _job_card(job: Job) -> dict:
    return JobCard.model_validate(job).model_dump()


def _cards_summary(cards: list[dict]) -> str:
    if not cards:
        return "No jobs found."
    lines = [
        f"- [{c['id']}] {c.get('job_title')} at {c.get('employer_name')} ({c.get('job_location')})"
        for c in cards
    ]
    return f"Found {len(cards)} job(s):\n" + "\n".join(lines)


# ── individual tools ─────────────────────────────────────────────────────────

async def _search_live_jobs(args: dict, ctx: ToolContext) -> ToolResult:
    query = (args.get("query") or "").strip()
    if not query:
        return ToolResult(content="A search query is required.")
    params = JobSearchQuery(
        query=query,
        location=args.get("location"),
        work_from_home=args.get("remote"),
        employment_types=args.get("employment_types"),
    )
    jobs = await asyncio.to_thread(getjobs, ctx.session, params)  # sync: requests + sync embeds

    # Mirror the /jobs/get_live_jobs bookkeeping so provenance + suggestions stay consistent.
    saved_query, changed = save_searched_query(ctx.session, query, ctx.user_id)
    write_traces(ctx.session, saved_query.id, [j.id for j in jobs])
    if changed:
        await invalidate_pool(ctx.arq, ctx.user_id)
    if should_regenerate(ctx.session, ctx.user_id):
        await ctx.arq.enqueue_job("regenerate_queries_for_user", ctx.user_id)

    cards = []
    for j in jobs[:MAX_LIVE_JOBS]:
        job = ctx.session.get(Job, j.id)
        if job:
            cards.append(_job_card(job))
    return ToolResult(content=_cards_summary(cards), jobs=cards)


async def _search_saved_jobs(args: dict, ctx: ToolContext) -> ToolResult:
    query = (args.get("query") or "").strip()
    k = int(args.get("k") or 5)
    if not query:
        return ToolResult(content="A search query is required.")
    # The jobs collection is shared across users (no per-user metadata), so no user filter.
    docs = await asyncio.to_thread(get_job_store().similarity_search, query, k)
    cards = []
    for d in docs:
        job = ctx.session.get(Job, d.metadata.get("job_id"))
        if job:
            cards.append(_job_card(job))
    return ToolResult(content=_cards_summary(cards), jobs=cards)


async def _get_job_details(args: dict, ctx: ToolContext) -> ToolResult:
    raw_job_id = args.get("job_id") or ctx.job_id
    if not raw_job_id:
        return ToolResult(content="No job specified.")
    job_id = _resolve_job_id(ctx.session, raw_job_id)
    if not job_id:
        return ToolResult(content=f"Job {raw_job_id} not found in the database. Please tell the user this job does not exist in our database instead of searching for it using search_live_jobs.")
    result = await asyncio.to_thread(score_job_for_user, ctx.user_id, job_id)
    if result is None:
        return ToolResult(content=f"Job {raw_job_id} not found in the database. Please tell the user this job does not exist in our database instead of searching for it using search_live_jobs.")
    payload = result["payload"]
    summary = (
        f"{payload.get('job_title')} at {payload.get('employer_name')} "
        f"({payload.get('job_location')}). Fit score: {result.get('fit')}. "
        f"{result.get('reason')}\nQualifications: {payload.get('qualifications')}\n"
        f"Responsibilities: {payload.get('responsibilities')}"
    )
    return ToolResult(content=summary, jobs=[_job_card(ctx.session.get(Job, job_id))])


async def _get_fit_score(args: dict, ctx: ToolContext) -> ToolResult:
    raw_job_id = args.get("job_id") or ctx.job_id
    if not raw_job_id:
        return ToolResult(content="No job specified.")
    job_id = _resolve_job_id(ctx.session, raw_job_id)
    if not job_id:
        return ToolResult(content=f"Job {raw_job_id} not found in the database. Please tell the user this job does not exist in our database instead of searching for it using search_live_jobs.")
    result = await asyncio.to_thread(score_job_for_user, ctx.user_id, job_id)
    if result is None:
        return ToolResult(content=f"Job {raw_job_id} not found in the database. Please tell the user this job does not exist in our database instead of searching for it using search_live_jobs.")
    matched = ", ".join(result.get("matched") or []) or "none"
    return ToolResult(
        content=(
            f"Fit score: {result.get('fit')}. {result.get('reason')} "
            f"Matched terms: {matched}."
        )
    )


async def _analyze_gap(args: dict, ctx: ToolContext) -> ToolResult:
    raw_job_id = args.get("job_id") or ctx.job_id
    job_id = _resolve_job_id(ctx.session, raw_job_id) if raw_job_id else None
    result = await artifacts.analyze_gap(ctx.session, ctx.user_id, job_id)
    art = result.model_dump()
    return ToolResult(
        content=(
            f"Gap analysis complete. Matched: {', '.join(result.matched_skills) or 'none'}. "
            f"Missing: {', '.join(result.missing_skills) or 'none'}. {result.summary}"
        ),
        artifact=art,
    )


async def _generate_roadmap(args: dict, ctx: ToolContext) -> ToolResult:
    target_role = (args.get("target_role") or "").strip()
    if not target_role:
        return ToolResult(content="A target role is required to build a roadmap.")
    raw_job_id = args.get("job_id") or ctx.job_id
    job_id = _resolve_job_id(ctx.session, raw_job_id) if raw_job_id else None
    previous = ctx.latest_artifact("roadmap") if callable(ctx.latest_artifact) else None
    draft = await artifacts.generate_roadmap(
        ctx.session, ctx.user_id, target_role,
        job_id=job_id,
        adjustments=args.get("adjustments"),
        previous=previous,
    )
    _auto_save(ctx, job_id)
    # Persist (update the conversation's roadmap in place, preserving goal status), then
    # return the stored read shape so the artifact carries ids + statuses.
    roadmap = roadmap_service.upsert_roadmap(
        ctx.session, ctx.user_id, ctx.conversation_id, job_id, draft
    )
    read = roadmap_service.get_roadmap_read(ctx.session, roadmap.id)
    goals = ", ".join(g.title for g in draft.goals)
    return ToolResult(
        content=f"Roadmap for {draft.target_role} with goals: {goals or 'none'}. {draft.summary}",
        artifact=read.model_dump() if read is not None else None,
    )


async def _draft_cover_letter(args: dict, ctx: ToolContext) -> ToolResult:
    raw_job_id = args.get("job_id") or ctx.job_id
    job_id = _resolve_job_id(ctx.session, raw_job_id) if raw_job_id else None
    previous = ctx.latest_artifact("cover_letter") if callable(ctx.latest_artifact) else None
    draft = await artifacts.draft_cover_letter(
        ctx.session, ctx.user_id,
        job_id=job_id,
        adjustments=args.get("adjustments"),
        previous=previous,
    )
    _auto_save(ctx, job_id)
    cover = cover_letter_service.upsert_cover_letter(
        ctx.session, ctx.user_id, ctx.conversation_id, job_id, draft
    )
    read = cover_letter_service.get_cover_letter_read(ctx.session, cover.id)
    return ToolResult(
        content="Cover letter drafted.",
        artifact=read.model_dump() if read is not None else None,
    )


_DISPATCH = {
    "search_live_jobs": _search_live_jobs,
    "search_saved_jobs": _search_saved_jobs,
    "get_job_details": _get_job_details,
    "get_fit_score": _get_fit_score,
    "analyze_gap": _analyze_gap,
    "generate_roadmap": _generate_roadmap,
    "draft_cover_letter": _draft_cover_letter,
}


async def dispatch(name: str, args: dict, ctx: ToolContext) -> ToolResult:
    handler = _DISPATCH.get(name)
    if handler is None:
        return ToolResult(content=f"Unknown tool: {name}")
    try:
        return await handler(args or {}, ctx)
    except HTTPException as e:
        return ToolResult(content=f"Cannot complete that: {e.detail}")
    except Exception as e:  # keep the loop alive; report the failure to the model
        return ToolResult(content=f"Tool {name} failed: {e}")
