from sqlmodel import SQLModel,Session,create_engine

from app.core.config import settings

db_url=settings.DATABASE_URL

engine=create_engine(db_url,echo=False,pool_pre_ping=True)

def create_db_and_tables()->None:
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session
