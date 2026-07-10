from contextlib import asynccontextmanager

from arq import create_pool
from fastapi import FastAPI

from app.core.database import create_db_and_tables
from app.task_manager.settings import arq_redis_settings
from app.user.routes.user import router as user_router
from app.cv.routes.cv import router as cv_router
from app.jobs.routes.job import router as job_router
from app.query_manager.routes.query import router as query_router
from app.suggestions.routes import router as suggestions_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    app.state.arq = await create_pool(arq_redis_settings())
    yield
    await app.state.arq.aclose()

app=FastAPI(title="J_buddy",lifespan=lifespan)

app.include_router(user_router)
app.include_router(cv_router)
app.include_router(job_router)
app.include_router(query_router)
app.include_router(suggestions_router)
