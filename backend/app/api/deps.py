from typing import Any, Optional

from fastapi import Depends, Header, HTTPException, status
from pymongo.database import Database

from app.core.config import settings
from app.core.database import get_db, next_id, strip_mongo_id
from app.core.security import decode_access_token, hash_password
from app.models.models import USERS, new_user_doc

DEFAULT_SKILLS = [
    "Java", "Python", "Django", "JavaScript", "React", "SQL",
    "Data Structures and Algorithms", "Machine Learning", "Generative AI",
    "LangChain", "RAG", "AI Agents",
]

DEFAULT_EDUCATION_DETAILS = [
    {"degree": "BCA (Bachelor of Computer Applications)", "status": "Graduate", "year": "2025"},
    {"degree": "MCA (Master of Computer Applications)", "status": "Currently Pursuing", "year": "Expected 2027"},
]

DEFAULT_SIGNATURE = (
    "Best regards,\n\n"
    "Mohit Nilesh Gaikwad\n"
    "MCA Candidate | BCA Graduate\n\n"
    "LinkedIn: https://www.linkedin.com/in/mohitgaikwad07/\n"
    "GitHub: https://github.com/MohitGaikwad07\n"
    "LeetCode: https://leetcode.com/u/mohitgaikwad/\n"
    "Contact: 8999957918"
)


def ensure_default_user(db: Database) -> dict[str, Any]:
    existing = db[USERS].find_one({}, sort=[("id", 1)])
    if existing:
        return strip_mongo_id(existing)

    user_id = next_id(db, USERS)
    user_doc = new_user_doc(
        user_id=user_id,
        name="Mohit Nilesh Gaikwad",
        email=settings.ADMIN_EMAIL or "mohit@jobpilot.local",
        password_hash=hash_password(settings.ADMIN_PASSWORD) if settings.ADMIN_PASSWORD else None,
        education="BCA Graduate, 2025 | Currently pursuing MCA (Expected graduation: 2027)",
        education_details=DEFAULT_EDUCATION_DETAILS,
        graduation_year=2027,
        headline="MCA Candidate | BCA Graduate",
        phone="8999957918",
        location="India",
        skills=DEFAULT_SKILLS,
        linkedin_url="https://www.linkedin.com/in/mohitgaikwad07/",
        github_url="https://github.com/MohitGaikwad07",
        leetcode_url="https://leetcode.com/u/mohitgaikwad/",
        signature_template=DEFAULT_SIGNATURE,
        follow_up_after_days=settings.FOLLOW_UP_AFTER_DAYS,
    )
    db[USERS].insert_one(user_doc)
    return strip_mongo_id(user_doc)


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if not payload:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session token.")
        user = db[USERS].find_one({"id": int(payload["sub"])})
        if user:
            return strip_mongo_id(user)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")

    if settings.REQUIRE_AUTH:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    return ensure_default_user(db)
