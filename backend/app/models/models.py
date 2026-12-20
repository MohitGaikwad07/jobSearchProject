"""MongoDB collection names and document schema builders for JobPilot AI."""
from datetime import datetime
from typing import Any, Optional

from app.core.database import utcnow

# Collection names
USERS = "users"
GMAIL_ACCOUNTS = "gmail_accounts"
RESUMES = "resumes"
JOB_APPLICATIONS = "job_applications"
EMAIL_DRAFTS = "email_drafts"
FOLLOW_UP_LOGS = "follow_up_logs"
COUNTERS = "counters"


def new_user_doc(
    *,
    user_id: int,
    name: str,
    email: str,
    password_hash: Optional[str] = None,
    education: str = "BCA Graduate, 2025 | Currently pursuing MCA (Expected graduation: 2027)",
    education_details: Optional[list[dict[str, Any]]] = None,
    graduation_year: Optional[int] = 2027,
    headline: str = "MCA Candidate | BCA Graduate",
    phone: str = "8999957918",
    location: str = "India",
    skills: Optional[list[str]] = None,
    linkedin_url: str = "https://www.linkedin.com/in/mohitgaikwad07/",
    github_url: str = "https://github.com/MohitGaikwad07",
    leetcode_url: str = "https://leetcode.com/u/mohitgaikwad/",
    signature_template: Optional[str] = None,
    follow_up_after_days: int = 7,
) -> dict[str, Any]:
    now = utcnow()
    return {
        "id": user_id,
        "name": name,
        "email": email.lower(),
        "password_hash": password_hash,
        "education": education,
        "education_details": education_details or [],
        "graduation_year": graduation_year,
        "headline": headline,
        "phone": phone,
        "location": location,
        "skills": skills or [],
        "linkedin_url": linkedin_url,
        "github_url": github_url,
        "leetcode_url": leetcode_url,
        "signature_template": signature_template,
        "follow_up_after_days": follow_up_after_days,
        "created_at": now,
        "updated_at": now,
    }


def new_gmail_account_doc(
    *,
    account_id: int,
    user_id: int,
    email_address: str,
    display_name: Optional[str],
    encrypted_refresh_token: str,
    scopes: list[str],
    is_default: bool = False,
    last_verified_at: Optional[datetime] = None,
) -> dict[str, Any]:
    now = utcnow()
    return {
        "id": account_id,
        "user_id": user_id,
        "email_address": email_address.lower(),
        "display_name": display_name,
        "encrypted_refresh_token": encrypted_refresh_token,
        "scopes": scopes,
        "connection_status": "connected",
        "is_default": is_default,
        "last_verified_at": last_verified_at or now,
        "created_at": now,
    }


def new_resume_doc(
    *,
    resume_id: int,
    user_id: int,
    resume_type: str,
    label: str,
    filename: str,
    stored_filename: str,
    file_path: str,
    file_size_bytes: int,
    page_count: int,
    sha256_hash: str,
    extracted_text: str,
    parsed_metadata: dict[str, Any],
    gridfs_file_id: Optional[str] = None,
) -> dict[str, Any]:
    return {
        "id": resume_id,
        "user_id": user_id,
        "resume_type": resume_type,
        "label": label,
        "filename": filename,
        "stored_filename": stored_filename,
        "file_path": file_path,
        "gridfs_file_id": gridfs_file_id,
        "file_size_bytes": file_size_bytes,
        "page_count": page_count,
        "sha256_hash": sha256_hash,
        "extracted_text": extracted_text,
        "parsed_metadata": parsed_metadata,
        "uploaded_at": utcnow(),
    }


def new_job_application_doc(**kwargs: Any) -> dict[str, Any]:
    now = utcnow()
    defaults: dict[str, Any] = {
        "role_category": "ai",
        "required_skills": [],
        "preferred_skills": [],
        "qualifications": [],
        "extracted_payload": {},
        "uncertain_fields": [],
        "source_summary": {},
        "recipient_candidates": [],
        "recipient_verification": {},
        "portal_only": False,
        "needs_resume_confirmation": False,
        "resume_analysis": {},
        "application_status": "Pending Approval",
        "follow_up_status": "none",
        "follow_up_count": 0,
        "next_follow_up_at": None,
        "agent_trace": [],
        "notes": None,
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(kwargs)
    return defaults


def new_email_draft_doc(**kwargs: Any) -> dict[str, Any]:
    now = utcnow()
    defaults: dict[str, Any] = {
        "quality_checks": {},
        "word_count": 0,
        "generation_provider": None,
        "approved_at": None,
        "sent_at": None,
        "gmail_message_id": None,
        "gmail_thread_id": None,
        "sending_status": "draft",
        "error_message": None,
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(kwargs)
    return defaults


def new_follow_up_log_doc(**kwargs: Any) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "attempt_number": 1,
        "status": "suggested",
        "gmail_message_id": None,
        "scheduled_for": None,
        "sent_at": None,
        "created_at": utcnow(),
    }
    defaults.update(kwargs)
    return defaults
