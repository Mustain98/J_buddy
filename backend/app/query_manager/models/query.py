from sqlmodel import SQLModel,Field
from datetime import datetime,timezone
from sqlalchemy import Column,DateTime,UniqueConstraint
import uuid

# Where a Query came from. Kept separate from `reason`, which is free-text prose.
SOURCE_AI="ai"
SOURCE_USER="user"

def _uuid()->str:
    return str(uuid.uuid4())

def utcnow()->datetime:
    return datetime.now(timezone.utc)

class Query(SQLModel,table=True):
    __tablename__="cv_queries"

    # One row per (user, query text). Searching an AI-suggested query promotes it to
    # source="user" rather than inserting a duplicate.
    __table_args__=(UniqueConstraint("user_id","query",name="uq_user_query"),)

    id:str=Field(primary_key=True,default_factory=_uuid)
    user_id:str=Field(foreign_key="users.id",nullable=False,index=True)
    query:str=Field(nullable=False)
    priority:int
    source:str=Field(default=SOURCE_AI,index=True)
    reason:str=Field(default="ai generated",max_length=300)
    created_at:datetime=Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True),nullable=False),
    )
    # default_factory only fires on insert — update paths must set this explicitly.
    updated_at:datetime=Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True),nullable=False),
    )

class QueryJobTrace(SQLModel,table=True):
    __tablename__="query_job_trace"

    __table_args__=(UniqueConstraint("query_id","job_id",name="uq_query_job"),)

    id:str=Field(primary_key=True,default_factory=_uuid)
    query_id:str=Field(foreign_key="cv_queries.id",ondelete="CASCADE",index=True)
    job_id:str=Field(foreign_key="jobs.id",ondelete="CASCADE",index=True)
    created_at:datetime=Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True),nullable=False),
    )
