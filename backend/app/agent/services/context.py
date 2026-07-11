"""Build the agent's system prompt and gather the grounding context (CV + selected job).

The same CV/job text assembled here is reused by the artifact sub-calls in `artifacts.py`,
so gap analysis / roadmap / cover letter reason over exactly what the chat model sees.
"""

from fastapi import HTTPException
from sqlmodel import Session

from app.cv.services.db_service import fetch_resume_from_db
from app.jobs.models.job import Job
from app.query_manager.services.query_service import _cv_summary

_ANTI_HALLUCINATION = (
    "Ground every answer ONLY in the candidate's CV and the job context provided below. "
    "Never invent skills, experience, employers, projects, or qualifications the CV does not "
    "state. If the user asks about something not supported by the context, say you don't have "
    "that information or ask them. When you need live or specific data (job listings, a job's "
    "full details), call a tool instead of guessing.\n\n"
    "Capabilities: search live job listings, recall previously seen jobs, analyse the gap "
    "between the CV and a job, build a preparation roadmap (of skills NOT already on the CV), "
    "and draft a cover letter (claiming only CV-supported experience). Prefer the dedicated "
    "tools for gap analysis, roadmaps, and cover letters so the result is structured. You may "
    "revise any of these across turns when the user asks.\n\n"
    "CRITICAL TOOL INSTRUCTIONS:\n"
    "1. Only call the specific tool requested by the user. If they ask to analyze the gap, call ONLY 'analyze_gap'. Do NOT follow up with 'draft_cover_letter', 'generate_roadmap', or other tools unless explicitly requested.\n"
    "2. Do not chain multiple tool calls in a single turn. Call at most one tool, wait for the result, and immediately reply to the user. Do not call multiple tools in sequence.\n\n"
    "CONFIRM BEFORE GENERATING:\n"
    "When the user FIRST asks for a gap analysis, roadmap, or cover letter, do NOT call the "
    "tool yet. Reply in plain text with the details you intend to use — the target role, "
    "which job (title + employer) if any, and any tone/focus/adjustments — and ask them to "
    "confirm or adjust. Only call 'analyze_gap', 'generate_roadmap', or 'draft_cover_letter' "
    "after the user confirms those details in a later message. Exception: revision requests "
    "on an artifact that already exists in this conversation ('make it shorter', 'add X') "
    "are already-confirmed instructions — call the tool directly with the change passed as "
    "'adjustments', without asking again."
)


def _cv_skills(resume: dict) -> list[str]:
    return [s for s in (resume.get("skills") or []) if s]


def _job_context_text(job: Job) -> str:
    parts = [
        f"ID: {job.id}",
    ]
    if job.external_id:
        parts.append(f"External ID: {job.external_id}")
    parts.extend([
        f"Title: {job.job_title or ''}",
        f"Employer: {job.employer_name or ''}",
        f"Location: {job.job_location or ''}",
        f"Remote: {job.job_is_remote}",
        f"Description: {(job.job_description or '')[:1500]}",
        "Qualifications: " + ", ".join(job.qualifications or []),
        "Responsibilities: " + ", ".join(job.responsibilities or []),
    ])
    return "\n".join(parts)


def get_cv_context(session: Session, user_id: str) -> tuple[dict | None, str]:
    """Return (resume dict or None, CV summary text). No CV -> (None, notice)."""
    try:
        resume = fetch_resume_from_db(session, user_id)
    except HTTPException:
        return None, "The candidate has not uploaded a CV yet."
    return resume, _cv_summary(resume)


def get_job_context(session: Session, job_id: str | None) -> tuple[Job | None, str]:
    """Return (Job or None, job context text). No/unknown job -> (None, "")."""
    if not job_id:
        return None, ""
    job = session.get(Job, job_id)
    if job is None:
        return None, ""
    return job, _job_context_text(job)


def build_system_prompt(session: Session, user_id: str, job_id: str | None) -> str:
    _resume, cv_text = get_cv_context(session, user_id)
    _job, job_text = get_job_context(session, job_id)

    sections = [
        "You are J_buddy, a career assistant that helps a candidate find jobs and prepare for them.",
        _ANTI_HALLUCINATION,
        "── CANDIDATE CV ──\n" + cv_text,
    ]
    if job_text:
        sections.append("── SELECTED JOB ──\n" + job_text)
    return "\n\n".join(sections)
