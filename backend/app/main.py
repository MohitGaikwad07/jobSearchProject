from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api import applications, auth, emails, gmail, health, profile, resumes
from app.api.deps import ensure_default_user
from app.core.config import settings
from app.core.database import close_mongo_client, ensure_indexes, get_database, ping_database
from app.core.logging_config import setup_logging
from app.core.rate_limit import limiter

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    import re
    safe_uri = re.sub(r"://([^:@/]+):([^@/]+)@", r"://\1:****@", settings.MONGODB_URI)
    logger.info(
        "Starting %s (MongoDB: %s / db=%s)",
        settings.APP_NAME,
        safe_uri,
        settings.MONGODB_DB_NAME,
    )
    db = get_database()
    if ping_database(db):
        ensure_indexes(db)
        ensure_default_user(db)
    else:
        logger.error("Could not connect to MongoDB at %s. Ensure MongoDB is running.", settings.MONGODB_URI)

    if not settings.gmail_configured:
        logger.warning("Gmail OAuth credentials not set — configure GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET in .env.")
    if not settings.available_llm_providers:
        logger.warning("No LLM API keys set — running with deterministic structured fallback until keys are added to .env.")
    yield
    close_mongo_client()


app = FastAPI(
    title="JobPilot AI API",
    description="Multimodal, multi-agent job application automation backend powered by LangGraph, FastAPI, MongoDB, and Gmail API.",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

allowed_origins = {
    settings.FRONTEND_URL.rstrip("/"),
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:4173",
}
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(allowed_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(gmail.router)
app.include_router(resumes.router)
app.include_router(applications.router)
app.include_router(emails.router)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "database": "mongodb",
        "status": "running",
        "docs": "/docs",
        "health": "/api/health",
    }
