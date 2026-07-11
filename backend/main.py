from contextlib import asynccontextmanager

from arq import create_pool
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import create_db_and_tables
from app.task_manager.settings import arq_redis_settings
from app.user.routes.user import router as user_router
from app.cv.routes.cv import router as cv_router
from app.jobs.routes.job import router as job_router
from app.query_manager.routes.query import router as query_router
from app.suggestions.routes import router as suggestions_router
from app.agent.routes.agent import router as agent_router
from app.agent.routes.roadmap import router as roadmap_router
from app.agent.routes.cover_letter import router as cover_letter_router
from app.board.routes import router as board_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    app.state.arq = await create_pool(arq_redis_settings())
    yield
    await app.state.arq.aclose()

app=FastAPI(title="J_buddy",lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user_router)
app.include_router(cv_router)
app.include_router(job_router)
app.include_router(query_router)
app.include_router(suggestions_router)
app.include_router(agent_router)
app.include_router(roadmap_router)
app.include_router(cover_letter_router)
app.include_router(board_router)
