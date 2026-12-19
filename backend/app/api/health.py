from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db, ping_database
from app.models.models import GMAIL_ACCOUNTS, RESUMES

router = APIRouter(prefix="/api", tags=["Health & Status"])


@router.get("/health")
def health_check(db: Database = Depends(get_db)):
    db_ok = ping_database(db)
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "database": "connected" if db_ok else "error",
        "database_dialect": "mongodb",
        "database_name": settings.MONGODB_DB_NAME,
    }


@router.get("/config/status")
def config_status(user: dict[str, Any] = Depends(get_current_user), db: Database = Depends(get_db)):
    gmail_count = db[GMAIL_ACCOUNTS].count_documents(
        {"user_id": user["id"], "connection_status": "connected"}
    )
    resumes = list(db[RESUMES].find({"user_id": user["id"]}, {"resume_type": 1}))
    has_ai_resume = any(r.get("resume_type") == "ai" for r in resumes)
    has_sw_resume = any(r.get("resume_type") == "software" for r in resumes)

    return {
        "gmail_oauth_configured": settings.gmail_configured,
        "gmail_connected_count": gmail_count,
        "resumes_uploaded": {"ai": has_ai_resume, "software": has_sw_resume},
        "llm_providers_configured": settings.available_llm_providers,
        "default_llm_provider": settings.DEFAULT_LLM_PROVIDER,
        "vision_configured": settings.vision_configured,
        "playwright_enabled": settings.PLAYWRIGHT_ENABLED,
        "celery_enabled": settings.USE_CELERY,
        "database_dialect": "mongodb",
        "database_name": settings.MONGODB_DB_NAME,
        "auth_required": settings.REQUIRE_AUTH,
        "ready_to_analyze": has_ai_resume or has_sw_resume,
        "ready_to_send": gmail_count > 0 and (has_ai_resume or has_sw_resume),
    }
