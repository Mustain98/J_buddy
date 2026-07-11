"""Structured artifact generation: gap analysis, preparation roadmap, cover letter.

Each is a focused `with_structured_output` call on the deterministic (temperature-0)
`get_chat()` model, grounded on the CV + selected job assembled in `context.py`. Returning
a Pydantic schema (rather than free text) keeps the output well-formed and hard to
hallucinate. All three accept optional `adjustments` + a `previous` draft so the agent can
revise across turns.
"""

import json

from fastapi import HTTPException
from sqlmodel import Session

from app.agent.schemas.agent_schema import CoverLetterDraft, GapAnalysis, RoadmapDraft
from app.agent.services.context import _cv_skills, get_cv_context, get_job_context
from app.core.llm import get_chat


def _require_cv(session: Session, user_id: str) -> tuple[dict, str]:
    resume, cv_text = get_cv_context(session, user_id)
    if resume is None:
        raise HTTPException(status_code=400, detail="Upload a CV first.")
    return resume, cv_text


def _require_job(session: Session, job_id: str | None) -> str:
    _job, job_text = get_job_context(session, job_id)
    if not job_text:
        raise HTTPException(status_code=400, detail="No job selected for this action.")
    return job_text


def _revision_note(adjustments: str | None, previous: dict | None) -> str:
    if not adjustments and not previous:
        return ""
    note = "\n\nThis is a revision."
    if previous:
        note += "\nPrevious version:\n" + json.dumps(previous, ensure_ascii=False)
    if adjustments:
        note += f"\nApply these changes: {adjustments}"
    return note


async def analyze_gap(session: Session, user_id: str, job_id: str | None) -> GapAnalysis:
    _resume, cv_text = _require_cv(session, user_id)
    job_text = _require_job(session, job_id)
    system = (
        "Compare the candidate's CV against the job. List which job requirements the CV "
        "already satisfies (matched_skills) and which it does not evidence (missing_skills). "
        "Use only what the CV and job state — do not invent skills. Be specific and honest."
    )
    user = f"CV:\n{cv_text}\n\nJOB:\n{job_text}"
    model = get_chat().with_structured_output(GapAnalysis)
    return await model.ainvoke([
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ])


async def generate_roadmap(
    session: Session,
    user_id: str,
    target_role: str,
    job_id: str | None = None,
    adjustments: str | None = None,
    previous: dict | None = None,
) -> RoadmapDraft:
    resume, cv_text = _require_cv(session, user_id)
    _job, job_text = get_job_context(session, job_id)
    have_skills = _cv_skills(resume)

    system = (
        "Build an ordered preparation roadmap for the target role. Each goal is a concrete "
        "skill/topic the candidate should learn, with why it matters and what to study/build. "
        "Group the goals into ordered phases, and give each goal a `phase` label that names a "
        "timeframe (e.g. 'Weeks 1-2', 'Weeks 3-4', 'Month 2'); goals in the same phase share "
        "the same label. Order goals so earlier phases come first. Write a `description` of "
        "2-4 sentences explaining what this roadmap prepares the candidate for and how it "
        "approaches the target, grounded in the CV and (if provided) the job — plus a "
        "one-line `summary`. "
        "CRITICAL: EXCLUDE any skill the candidate already has (listed below) — only include "
        "genuine gaps. Ground the roadmap in the target role and, if provided, the job. Do not "
        "invent requirements."
    )
    user = (
        f"Target role: {target_role}\n"
        f"Skills already on the CV (EXCLUDE these): {', '.join(have_skills) or 'none'}\n\n"
        f"CV:\n{cv_text}"
    )
    if job_text:
        user += f"\n\nJOB:\n{job_text}"
    user += _revision_note(adjustments, previous)

    model = get_chat().with_structured_output(RoadmapDraft)
    return await model.ainvoke([
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ])


async def draft_cover_letter(
    session: Session,
    user_id: str,
    job_id: str | None,
    adjustments: str | None = None,
    previous: dict | None = None,
) -> CoverLetterDraft:
    _resume, cv_text = _require_cv(session, user_id)
    job_text = _require_job(session, job_id)

    system = (
        "Write a concise, professional cover letter for the candidate applying to this job. "
        "Claim ONLY experience, skills, and achievements present in the CV — never fabricate. "
        "Tie the candidate's real background to the job's needs."
    )
    user = f"CV:\n{cv_text}\n\nJOB:\n{job_text}" + _revision_note(adjustments, previous)

    model = get_chat().with_structured_output(CoverLetterDraft)
    return await model.ainvoke([
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ])
