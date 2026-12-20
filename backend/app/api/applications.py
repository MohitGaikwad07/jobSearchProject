import hashlib
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.agents.workflow import jobpilot_workflow
from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db, next_id, strip_mongo_id, utcnow
from app.core.rate_limit import limiter
from app.core.security import validate_image_upload
from app.models.models import (
    EMAIL_DRAFTS,
    FOLLOW_UP_LOGS,
    GMAIL_ACCOUNTS,
    JOB_APPLICATIONS,
    RESUMES,
    new_email_draft_doc,
    new_follow_up_log_doc,
    new_job_application_doc,
)
from app.schemas.schemas import (
    ApplicationResponse,
    ApplicationUpdateRequest,
    DashboardStatsResponse,
    EmailDraftResponse,
    FollowUpLogResponse,
)
from app.services.email_quality import ensure_signature_in_body, render_safe_html_email

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Applications"])


def _compute_dedupe_key(company: str | None, title: str | None, recipient: str | None, url: str | None) -> str:
    norm_c = re.sub(r"\W+", "", (company or "").lower())
    norm_t = re.sub(r"\W+", "", (title or "").lower())
    norm_r = (recipient or "").strip().lower()
    norm_u = (url or "").strip().lower().split("?")[0]
    raw = f"{norm_c}|{norm_t}|{norm_r or norm_u}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _find_duplicate(db: Database, user_id: int, app_doc: dict[str, Any]) -> dict | None:
    or_conditions: list[dict[str, Any]] = []
    if app_doc.get("dedupe_key"):
        or_conditions.append({"dedupe_key": app_doc["dedupe_key"]})
    if app_doc.get("company_name") and app_doc.get("job_title"):
        or_conditions.append({
            "company_name": {"$regex": f"^{re.escape(app_doc['company_name'])}$", "$options": "i"},
            "job_title": {"$regex": f"^{re.escape(app_doc['job_title'])}$", "$options": "i"},
        })
    if not or_conditions:
        return None

    dup = db[JOB_APPLICATIONS].find_one(
        {
            "user_id": user_id,
            "id": {"$ne": app_doc["id"]},
            "application_status": {"$ne": "Cancelled"},
            "$or": or_conditions,
        },
        sort=[("created_at", DESCENDING)],
    )
    if not dup:
        return None
    created = dup["created_at"]
    return {
        "existing_application_id": dup["id"],
        "company_name": dup.get("company_name"),
        "job_title": dup.get("job_title"),
        "status": dup.get("application_status"),
        "created_at": created.isoformat() if isinstance(created, datetime) else str(created),
        "already_sent": dup.get("application_status") == "Sent",
    }


def serialize_application(app_doc: dict[str, Any], db: Database, include_dup: bool = True) -> ApplicationResponse:
    latest_draft = db[EMAIL_DRAFTS].find_one({"application_id": app_doc["id"]}, sort=[("id", DESCENDING)])
    follow_ups = list(
        db[FOLLOW_UP_LOGS].find({"application_id": app_doc["id"]}).sort([("created_at", DESCENDING)])
    )
    resume = (
        db[RESUMES].find_one({"id": app_doc["selected_resume_id"]}, {"filename": 1})
        if app_doc.get("selected_resume_id")
        else None
    )
    dup = _find_duplicate(db, app_doc["user_id"], app_doc) if include_dup else None

    return ApplicationResponse(
        id=app_doc["id"],
        company_name=app_doc.get("company_name"),
        job_title=app_doc.get("job_title"),
        role_category=app_doc.get("role_category", "ai"),
        job_url=app_doc.get("job_url"),
        company_website=app_doc.get("company_website"),
        job_description=app_doc.get("job_description"),
        required_skills=app_doc.get("required_skills") or [],
        preferred_skills=app_doc.get("preferred_skills") or [],
        qualifications=app_doc.get("qualifications") or [],
        experience_required=app_doc.get("experience_required"),
        job_location=app_doc.get("job_location"),
        employment_type=app_doc.get("employment_type"),
        salary=app_doc.get("salary"),
        uncertain_fields=app_doc.get("uncertain_fields") or [],
        source_summary=app_doc.get("source_summary") or {},
        recipient_email=app_doc.get("recipient_email"),
        recipient_candidates=app_doc.get("recipient_candidates") or [],
        recipient_verification=app_doc.get("recipient_verification") or {},
        portal_only=bool(app_doc.get("portal_only")),
        sender_email=app_doc.get("sender_email"),
        selected_resume_id=app_doc.get("selected_resume_id"),
        selected_resume_type=app_doc.get("selected_resume_type"),
        selected_resume_filename=resume.get("filename") if resume else None,
        ai_resume_score=app_doc.get("ai_resume_score"),
        software_resume_score=app_doc.get("software_resume_score"),
        selection_reason=app_doc.get("selection_reason"),
        needs_resume_confirmation=bool(app_doc.get("needs_resume_confirmation")),
        resume_analysis=app_doc.get("resume_analysis") or {},
        application_status=app_doc.get("application_status", "Pending Approval"),
        follow_up_status=app_doc.get("follow_up_status", "none"),
        follow_up_count=int(app_doc.get("follow_up_count", 0)),
        next_follow_up_at=app_doc.get("next_follow_up_at"),
        agent_trace=app_doc.get("agent_trace") or [],
        notes=app_doc.get("notes"),
        duplicate_warning=dup,
        latest_draft=EmailDraftResponse.model_validate(strip_mongo_id(latest_draft)) if latest_draft else None,
        follow_ups=[FollowUpLogResponse.model_validate(strip_mongo_id(f)) for f in follow_ups],
        created_at=app_doc["created_at"],
        updated_at=app_doc["updated_at"],
    )


@router.get("/dashboard/stats", response_model=DashboardStatsResponse)
def dashboard_stats(user: dict[str, Any] = Depends(get_current_user), db: Database = Depends(get_db)):
    apps = list(db[JOB_APPLICATIONS].find({"user_id": user["id"]}).sort([("created_at", DESCENDING)]))
    now = datetime.now(timezone.utc)
    follow_up_due = 0
    for a in apps:
        nfa = a.get("next_follow_up_at")
        if a.get("application_status") == "Sent" and a.get("follow_up_status") not in {"replied", "sent"} and nfa:
            nfa_tz = nfa if nfa.tzinfo else nfa.replace(tzinfo=timezone.utc)
            if nfa_tz <= now:
                follow_up_due += 1
        elif a.get("application_status") == "Follow-up Due":
            follow_up_due += 1

    return DashboardStatsResponse(
        total_applications=len(apps),
        emails_sent=sum(1 for a in apps if a.get("application_status") == "Sent"),
        pending_approval=sum(1 for a in apps if a.get("application_status") == "Pending Approval"),
        failed_applications=sum(1 for a in apps if a.get("application_status") == "Failed"),
        ai_applications=sum(1 for a in apps if a.get("role_category") == "ai"),
        software_applications=sum(1 for a in apps if a.get("role_category") == "software"),
        follow_up_due=follow_up_due,
        drafts=sum(1 for a in apps if a.get("application_status") == "Draft"),
        recent_applications=[serialize_application(a, db, include_dup=False) for a in apps[:8]],
    )


@router.post("/applications/analyze")
@limiter.limit("30/minute")
async def analyze_job_application(
    request: Request,
    pasted_text: str = Form(default=""),
    urls_text: str = Form(default=""),
    screenshots: list[UploadFile] = File(default=[]),
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Run the full 5-agent LangGraph pipeline on combined text, screenshot, and URL inputs."""
    url_list = [u.strip() for u in re.split(r"[\n,\s]+", urls_text or "") if u.strip()]
    if not pasted_text.strip() and not url_list and not screenshots:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one input: pasted job text, screenshot(s), or job URL(s).",
        )

    if len(screenshots) > settings.MAX_SCREENSHOTS_PER_SUBMISSION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {settings.MAX_SCREENSHOTS_PER_SUBMISSION} screenshots allowed per submission.",
        )

    shot_payloads = []
    for shot in screenshots:
        if not shot.filename:
            continue
        data = await shot.read()
        validate_image_upload(shot.filename, shot.content_type or "", data, settings.MAX_SCREENSHOT_SIZE_MB)
        shot_payloads.append({
            "filename": shot.filename,
            "content_type": shot.content_type or "image/png",
            "bytes": data,
        })

    resume_docs = list(db[RESUMES].find({"user_id": user["id"]}))
    resume_dicts = [
        {
            "id": r["id"],
            "resume_type": r["resume_type"],
            "filename": r["filename"],
            "extracted_text": r.get("extracted_text", ""),
            "parsed_metadata": r.get("parsed_metadata") or {},
        }
        for r in resume_docs
    ]

    default_gmail = db[GMAIL_ACCOUNTS].find_one(
        {"user_id": user["id"], "connection_status": "connected"},
        sort=[("is_default", DESCENDING), ("created_at", ASCENDING)],
    )

    profile_dict = {
        "name": user["name"],
        "email": user["email"],
        "education": user.get("education"),
        "headline": user.get("headline"),
        "skills": user.get("skills") or [],
        "linkedin_url": user.get("linkedin_url"),
        "github_url": user.get("github_url"),
        "leetcode_url": user.get("leetcode_url"),
        "phone": user.get("phone"),
        "signature_template": user.get("signature_template"),
    }

    initial_state = {
        "raw_text": pasted_text,
        "screenshots": shot_payloads,
        "urls": url_list,
        "user_profile": profile_dict,
        "resumes": resume_dicts,
        "agent_trace": [],
        "warnings": [],
        "errors": [],
        "quality_retries": 0,
    }

    try:
        result = jobpilot_workflow.invoke(initial_state)
    except Exception as exc:
        logger.exception("LangGraph workflow execution failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Multi-agent analysis failed: {exc}",
        )

    extracted = result.get("extracted_job") or {}
    selection = result.get("resume_selection") or {}
    research = result.get("email_research") or {}
    draft = result.get("email_draft") or {}

    role_cat = selection.get("selected_resume_type") or "ai"
    recipient = research.get("preferred_email")
    job_url = extracted.get("application_url") or (url_list[0] if url_list else None)

    app_id = next_id(db, JOB_APPLICATIONS)
    app_doc = new_job_application_doc(
        id=app_id,
        user_id=user["id"],
        company_name=extracted.get("company_name"),
        job_title=extracted.get("job_title"),
        role_category=role_cat,
        job_url=job_url,
        company_website=extracted.get("official_company_website"),
        job_description=extracted.get("job_description"),
        required_skills=extracted.get("required_skills") or [],
        preferred_skills=extracted.get("preferred_skills") or [],
        qualifications=extracted.get("qualifications") or [],
        experience_required=extracted.get("experience_required"),
        job_location=extracted.get("job_location"),
        employment_type=extracted.get("employment_type"),
        salary=extracted.get("salary"),
        extracted_payload=extracted,
        uncertain_fields=extracted.get("uncertain_fields") or [],
        source_summary=result.get("source_summary") or {},
        recipient_email=recipient,
        recipient_candidates=research.get("candidates") or [],
        recipient_verification=research.get("verification") or {},
        portal_only=bool(extracted.get("portal_only")),
        sender_email=default_gmail["email_address"] if default_gmail else None,
        selected_resume_id=selection.get("selected_resume_id"),
        selected_resume_type=selection.get("selected_resume_type"),
        ai_resume_score=selection.get("ai_resume_score"),
        software_resume_score=selection.get("software_resume_score"),
        selection_reason=selection.get("reason"),
        needs_resume_confirmation=bool(selection.get("needs_user_confirmation")),
        resume_analysis={
            "matched_ai_skills": selection.get("matched_ai_skills") or [],
            "matched_software_skills": selection.get("matched_software_skills") or [],
            "relevant_projects": selection.get("relevant_projects") or [],
        },
        application_status="Pending Approval",
        dedupe_key=_compute_dedupe_key(extracted.get("company_name"), extracted.get("job_title"), recipient, job_url),
        agent_trace=result.get("agent_trace") or [],
    )
    db[JOB_APPLICATIONS].insert_one(app_doc)

    draft_doc = new_email_draft_doc(
        id=next_id(db, EMAIL_DRAFTS),
        application_id=app_id,
        subject=draft.get("subject") or f"Application for {app_doc.get('job_title') or 'Open Role'} – {user['name']}",
        body_html=draft.get("body_html") or "",
        body_text=draft.get("body_text") or "",
        attachment_resume_id=draft.get("attachment_resume_id"),
        quality_checks=draft.get("quality_checks") or {},
        word_count=draft.get("word_count") or 0,
        generation_provider=draft.get("provider"),
        sending_status="draft",
    )
    db[EMAIL_DRAFTS].insert_one(draft_doc)

    return {
        "application": serialize_application(app_doc, db),
        "warnings": result.get("warnings") or [],
    }


@router.get("/applications", response_model=list[ApplicationResponse])
def list_applications(
    search: Optional[str] = Query(default=None),
    role_category: Optional[str] = Query(default=None),
    app_status: Optional[str] = Query(default=None, alias="status"),
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    query: dict[str, Any] = {"user_id": user["id"]}
    if search and search.strip():
        pattern = re.escape(search.strip())
        query["$or"] = [
            {"company_name": {"$regex": pattern, "$options": "i"}},
            {"job_title": {"$regex": pattern, "$options": "i"}},
            {"recipient_email": {"$regex": pattern, "$options": "i"}},
        ]
    if role_category in {"ai", "software"}:
        query["role_category"] = role_category
    if app_status and app_status.lower() != "all":
        query["application_status"] = app_status

    apps = list(db[JOB_APPLICATIONS].find(query).sort([("created_at", DESCENDING)]))
    return [serialize_application(a, db) for a in apps]


@router.get("/applications/{application_id}", response_model=ApplicationResponse)
def get_application(
    application_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    app_doc = db[JOB_APPLICATIONS].find_one({"id": application_id, "user_id": user["id"]})
    if not app_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    return serialize_application(app_doc, db)


@router.patch("/applications/{application_id}", response_model=ApplicationResponse)
def update_application(
    application_id: int,
    payload: ApplicationUpdateRequest,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    app_doc = db[JOB_APPLICATIONS].find_one({"id": application_id, "user_id": user["id"]})
    if not app_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    data = payload.model_dump(exclude_unset=True)
    merged = {**app_doc, **data}
    data["dedupe_key"] = _compute_dedupe_key(
        merged.get("company_name"),
        merged.get("job_title"),
        merged.get("recipient_email"),
        merged.get("job_url"),
    )
    data["updated_at"] = utcnow()
    db[JOB_APPLICATIONS].update_one({"id": application_id}, {"$set": data})
    updated = db[JOB_APPLICATIONS].find_one({"id": application_id})
    return serialize_application(updated, db)


@router.delete("/applications/{application_id}")
def delete_application(
    application_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    app_doc = db[JOB_APPLICATIONS].find_one({"id": application_id, "user_id": user["id"]})
    if not app_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    db[EMAIL_DRAFTS].delete_many({"application_id": application_id})
    db[FOLLOW_UP_LOGS].delete_many({"application_id": application_id})
    db[JOB_APPLICATIONS].delete_one({"id": application_id})
    return {"deleted": True, "id": application_id}


@router.post("/applications/{application_id}/follow-up/draft", response_model=FollowUpLogResponse)
def suggest_follow_up_draft(
    application_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Prepare a polite follow-up email draft for user approval (never auto-sends)."""
    app_doc = db[JOB_APPLICATIONS].find_one({"id": application_id, "user_id": user["id"]})
    if not app_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    if app_doc.get("application_status") not in {"Sent", "Follow-up Due"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Follow-ups can only be drafted for sent applications.")
    if int(app_doc.get("follow_up_count", 0)) >= settings.MAX_FOLLOW_UPS_PER_APPLICATION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum follow-up limit ({settings.MAX_FOLLOW_UPS_PER_APPLICATION}) reached to avoid excessive emailing.",
        )

    attempt = int(app_doc.get("follow_up_count", 0)) + 1
    company = app_doc.get("company_name") or "your team"
    role = app_doc.get("job_title") or "the open role"
    subject = f"Follow-up: Application for {role} – {user['name']}"
    raw_body = (
        f"Dear {company} Hiring Team,\n\n"
        f"I hope you are doing well. I wanted to politely follow up on my recent application for the {role} position at {company}. "
        f"I remain very interested in the opportunity and would be glad to share any additional details or schedule a conversation.\n\n"
        f"Thank you for your time and consideration."
    )
    body_text = ensure_signature_in_body(raw_body, user)
    body_html = render_safe_html_email(body_text, user)

    log_doc = new_follow_up_log_doc(
        id=next_id(db, FOLLOW_UP_LOGS),
        application_id=application_id,
        attempt_number=attempt,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
        status="suggested",
        scheduled_for=datetime.now(timezone.utc) + timedelta(days=int(user.get("follow_up_after_days", 7))),
    )
    db[FOLLOW_UP_LOGS].insert_one(log_doc)
    db[JOB_APPLICATIONS].update_one(
        {"id": application_id},
        {"$set": {"follow_up_status": "drafted", "updated_at": utcnow()}},
    )
    return strip_mongo_id(log_doc)
