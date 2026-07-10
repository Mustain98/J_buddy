from app.core.database import engine
from app.core.llm import get_embeddings
from langchain_postgres import PGVector
from langchain_core.documents import Document
from functools import lru_cache
from app.jobs.models.job import Job

COLLECTION_NAME="jobs"

@lru_cache
def get_job_store()->PGVector:
    return PGVector(
        embeddings=get_embeddings(),
        collection_name=COLLECTION_NAME,
        connection=engine,
        use_jsonb=True,
    )

def _job_text(job:Job)->str:
    parts=[
        f"Title:{job.job_title or ''}",
        f"Company:{job.employer_name or ''}",
        f"Location:{job.job_location or ''}",
        f"Description:{job.job_description or ''}",
        "Qualification: " + ", ".join(job.qualifications or []),
        "Responsibilities: "+ ", ".join(job.responsibilities or []),
    ]
    return "\n".join(p for p in parts if p.strip().split(":",1)[-1].strip())

def _job_document(job:Job)->Document:
    return Document(
        page_content=_job_text(job),
        metadata={
            "job_id":str(job.id),
            "external_id":job.external_id,
            "employer_name":job.employer_name,
            "job_is_remote":job.job_is_remote,
            "job_country":job.job_country
        },
    )

def index_job(job:Job)->None:
    store=get_job_store()
    doc_id=str(job.id)
    store.delete(ids=[doc_id])
    if _job_text(job).strip():
        store.add_documents([_job_document(job)],ids=[doc_id])

def build_job_documents(jobs:list[Job])->dict[str,Document]:
    """Materialize Documents from in-memory Job attributes. Callers that commit before
    indexing must call this PRE-commit — expired ORM objects would otherwise lazy-refresh
    with one SELECT per job. Deduped by id (a listing can repeat across JSearch pages)."""
    return {str(job.id):_job_document(job) for job in jobs if _job_text(job).strip()}

def index_job_documents(docs_by_id:dict[str,Document],chunk:int=50)->None:
    """Embed and store prepared job documents with one Jina call per `chunk` instead of
    one per job. Uncapped fetches (num_pages=20 ≈ 200 jobs) would otherwise make hundreds
    of sequential embedding round trips."""
    pairs=list(docs_by_id.items())
    if not pairs:
        return
    store=get_job_store()
    store.delete(ids=[doc_id for doc_id,_ in pairs])  # re-index upserts, never duplicates
    for start in range(0,len(pairs),chunk):
        batch=pairs[start:start+chunk]
        store.add_documents([doc for _,doc in batch],ids=[doc_id for doc_id,_ in batch])

def index_jobs_batch(jobs:list[Job],chunk:int=50)->None:
    index_job_documents(build_job_documents(jobs),chunk)