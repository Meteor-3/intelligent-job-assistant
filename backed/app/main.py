# FastAPI Application Entry Point
# 智能求职辅助系统后端服务

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import engine, Base, run_migrations
from app.core.logger import setup_logger
from app.services.ai_client import close_ai_client

# Import all routers
from app.routers.auth import router as auth_router
from app.routers.resumes import router as resumes_router
from app.routers.resume_generator import router as resume_generator_router
from app.routers.questions import router as questions_router
from app.routers.interview_ws import (
    router as interview_ws_router,
    rest_router as interview_rest_router,
)
from app.routers.job_categories import router as job_categories_router
from app.routers.jobs import router as jobs_router
from app.routers.reports import router as reports_router
from app.routers.interviews import router as interviews_router
from app.routers.job_templates import router as job_templates_router
from app.routers.favorites import router as favorites_router

settings = get_settings()
logger = setup_logger(__name__)


def _summarize_migration_results(results: dict) -> str:
    bool_items = {key: value for key, value in results.items() if isinstance(value, bool)}
    applied = sum(1 for value in bool_items.values() if value)
    skipped = sum(1 for value in bool_items.values() if not value)
    users_migrated = results.get("users_migrated", 0)
    return (
        f"Migrations completed (applied={applied}, already_up_to_date={skipped}, "
        f"users_migrated={users_migrated})"
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting application...")
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created/verified")
    migration_results = run_migrations()
    logger.info(_summarize_migration_results(migration_results))
    logger.debug("Migration details: %s", migration_results)
    yield
    # Shutdown
    logger.info("Shutting down application...")
    await close_ai_client()


app = FastAPI(
    title="智能求职辅助系统 API",
    version="1.0.0",
    description="智能求职辅助系统后端服务",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all routers
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(resumes_router, prefix=settings.API_V1_STR)
app.include_router(resume_generator_router, prefix=settings.API_V1_STR)
app.include_router(questions_router, prefix=settings.API_V1_STR)
app.include_router(interview_ws_router, prefix=settings.API_V1_STR)  # WebSocket
app.include_router(interview_ws_router)
app.include_router(interview_rest_router, prefix=settings.API_V1_STR)  # REST API
app.include_router(job_categories_router, prefix=settings.API_V1_STR)
app.include_router(jobs_router, prefix=settings.API_V1_STR)
app.include_router(reports_router, prefix=settings.API_V1_STR)
app.include_router(interviews_router, prefix=settings.API_V1_STR)
app.include_router(job_templates_router, prefix=settings.API_V1_STR)
app.include_router(favorites_router, prefix=settings.API_V1_STR)


@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "ok", "message": "智能求职辅助系统 API 运行中"}


@app.get("/health")
async def health_check():
    """Detailed health check."""
    return {"status": "healthy", "version": "1.0.0", "database": "connected"}
