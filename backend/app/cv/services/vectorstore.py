"""CV section RAG over a langchain-postgres PGVector store.

Each CV is chunked semantically by section: skills (one grouped chunk) and each
experience / project / education / certification as its own chunk. Every chunk is
a LangChain Document (metadata: type, resume_id, user_id) embedded with Jina and
stored in PGVector. All of a user's resumes stay indexed; retrieval is a similarity
search scoped to the user's CURRENT resume (switching CVs needs no re-embedding).
"""

from functools import lru_cache

from langchain_core.documents import Document
from langchain_postgres import PGVector
from sqlmodel import Session, select

from app.core.database import engine
from app.core.llm import get_embeddings
from app.cv.models.cv import (
    ResumeSkill,
    ResumeEducation,
    ResumeExperience,
    ResumeProject,
    ResumeCertification,
)

COLLECTION_NAME = "cv_sections"


@lru_cache
def get_store() -> PGVector:
    return PGVector(
        embeddings=get_embeddings(),
        collection_name=COLLECTION_NAME,
        connection=engine,  # reuse the app engine (prepared statements disabled for PgBouncer)
        use_jsonb=True,
    )


# ── section → text ──────────────────────────────────────────────────────────

def _experience_text(e: ResumeExperience) -> str:
    return f"Experience: {e.role or ''} at {e.organization or ''}: {(e.description or '')[:500]}".strip()


def _project_text(p: ResumeProject) -> str:
    parts = [f"Project: {p.name or ''}".rstrip()]
    if p.technology:
        parts.append(f"({p.technology})")
    if p.description:
        parts.append(f": {p.description[:500]}")
    return " ".join(parts).strip()


def _education_text(e: ResumeEducation) -> str:
    text = f"Education: {e.degree or ''} from {e.institution or ''}"
    if e.year:
        text += f" ({e.year})"
    if e.gpa:
        text += f", GPA: {e.gpa}"
    return text.strip()


def _skills_id(resume_id: str) -> str:
    return f"{resume_id}:skills"


# ── indexing ────────────────────────────────────────────────────────────────

def index_resume_sections(
    session: Session, resume_id: str, user_id: str, stale_ids: list[str]
) -> int:
    """Purge the resume's previous chunks, then embed and store the current ones.

    Returns the number of chunks stored.
    """
    store = get_store()

    # Remove chunks from a previous upload (old per-item ids + the skills chunk).
    to_delete = [*stale_ids, _skills_id(resume_id)]
    if to_delete:
        store.delete(ids=to_delete)

    docs: list[Document] = []
    ids: list[str] = []

    def add(doc_id: str, text: str, section_type: str) -> None:
        if text and text.strip():
            docs.append(Document(
                page_content=text,
                metadata={"type": section_type, "resume_id": resume_id, "user_id": user_id},
            ))
            ids.append(doc_id)

    skills = session.exec(select(ResumeSkill).where(ResumeSkill.resume_id == resume_id)).all()
    skill_names = [s.skill for s in skills if s.skill]
    if skill_names:
        add(_skills_id(resume_id), "Skills: " + ", ".join(skill_names), "skills")

    for e in session.exec(select(ResumeExperience).where(ResumeExperience.resume_id == resume_id)).all():
        add(e.id, _experience_text(e), "experience")
    for p in session.exec(select(ResumeProject).where(ResumeProject.resume_id == resume_id)).all():
        add(p.id, _project_text(p), "project")
    for e in session.exec(select(ResumeEducation).where(ResumeEducation.resume_id == resume_id)).all():
        add(e.id, _education_text(e), "education")
    for c in session.exec(select(ResumeCertification).where(ResumeCertification.resume_id == resume_id)).all():
        add(c.id, f"Certification: {c.certification}", "certification")

    if docs:
        store.add_documents(docs, ids=ids)
    return len(docs)


def delete_resume_chunks(ids: list[str]) -> None:
    """Purge a deleted resume's chunks by their document ids."""
    if ids:
        get_store().delete(ids=ids)


# ── retrieval ───────────────────────────────────────────────────────────────

def search_cv(session: Session, user_id: str, query: str, k: int = 5) -> list[Document]:
    """Similarity search over the user's CURRENT resume only."""
    from app.cv.services.db_service import get_current_resume

    resume = get_current_resume(session, user_id)
    if resume is None:
        return []
    return get_store().similarity_search(
        query, k=k, filter={"user_id": user_id, "resume_id": resume.id}
    )
