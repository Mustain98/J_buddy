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

def index_job(job:Job)->None:
    store=get_job_store()
    doc_id=str(job.id)
    store.delete(ids=[doc_id])
    text=_job_text(job)
    if text.strip():
        store.add_documents(
            [Document(
                page_content=text,
                metadata={
                    "job_id":doc_id,
                    "external_id":job.external_id,
                    "employer_name":job.employer_name,
                    "job_is_remote":job.job_is_remote,
                    "job_country":job.job_country
                },
            )],
            ids=[doc_id]
        )