import logging
from datetime import datetime, timezone
from typing import Any, Optional

from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument
from pymongo.database import Database

from app.core.config import settings

logger = logging.getLogger(__name__)

_client: Optional[MongoClient] = None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_mongo_client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(
            settings.MONGODB_URI,
            serverSelectionTimeoutMS=5000,
            tz_aware=True,
        )
    return _client


def get_database() -> Database:
    return get_mongo_client()[settings.MONGODB_DB_NAME]


def get_db() -> Database:
    """FastAPI dependency returning the active MongoDB database handle."""
    return get_database()


def close_mongo_client() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None


def next_id(db: Database, collection_name: str) -> int:
    """Atomically generate a sequential integer ID using a MongoDB counters collection."""
    doc = db.counters.find_one_and_update(
        {"_id": collection_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


def ensure_indexes(db: Database) -> None:
    """Create MongoDB unique constraints and query indexes idempotently."""
    # users
    db.users.create_index([("id", ASCENDING)], unique=True)
    db.users.create_index([("email", ASCENDING)], unique=True)

    # gmail_accounts
    db.gmail_accounts.create_index([("id", ASCENDING)], unique=True)
    db.gmail_accounts.create_index(
        [("user_id", ASCENDING), ("email_address", ASCENDING)],
        unique=True,
        name="uq_user_gmail_email",
    )

    # resumes
    db.resumes.create_index([("id", ASCENDING)], unique=True)
    db.resumes.create_index([("user_id", ASCENDING), ("resume_type", ASCENDING)])

    # job_applications
    db.job_applications.create_index([("id", ASCENDING)], unique=True)
    db.job_applications.create_index([("user_id", ASCENDING), ("application_status", ASCENDING)])
    db.job_applications.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    db.job_applications.create_index([("company_name", ASCENDING), ("job_title", ASCENDING)])
    db.job_applications.create_index([("dedupe_key", ASCENDING)])

    # email_drafts
    db.email_drafts.create_index([("id", ASCENDING)], unique=True)
    db.email_drafts.create_index([("application_id", ASCENDING), ("id", DESCENDING)])
    db.email_drafts.create_index([("gmail_message_id", ASCENDING)])

    # follow_up_logs
    db.follow_up_logs.create_index([("id", ASCENDING)], unique=True)
    db.follow_up_logs.create_index([("application_id", ASCENDING), ("created_at", DESCENDING)])

    logger.info("MongoDB indexes ensured on database '%s'.", db.name)


def ping_database(db: Optional[Database] = None) -> bool:
    try:
        target = db if db is not None else get_database()
        target.command("ping")
        return True
    except Exception as exc:
        logger.warning("MongoDB ping failed: %s", exc)
        return False


def strip_mongo_id(doc: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Remove internal MongoDB ObjectId field before returning via Pydantic/JSON."""
    if doc is None:
        return None
    out = dict(doc)
    out.pop("_id", None)
    return out
