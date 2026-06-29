from sqlalchemy import text
from sqlmodel import SQLModel,Session,create_engine

from app.core.config import settings

def _psycopg_url(url:str)->str:
    # Use the psycopg (v3) driver explicitly — psycopg2 is not installed.
    if url.startswith("postgresql+psycopg://"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://","postgresql+psycopg://",1)
    if url.startswith("postgres://"):
        return url.replace("postgres://","postgresql+psycopg://",1)
    return url

db_url=_psycopg_url(settings.DATABASE_URL)

# Supabase's transaction pooler (port 6543 / PgBouncer) does not support
# server-side prepared statements, which psycopg v3 uses by default. Disabling
# them (prepare_threshold=None) avoids "prepared statement already exists".
engine=create_engine(
    db_url,
    echo=False,
    pool_pre_ping=True,
    connect_args={"prepare_threshold":None},
)

def create_db_and_tables()->None:
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session
