import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.agents.email_agent import email_generation_node
from app.api.applications import _find_duplicate, serialize_application
from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db, utcnow
from app.models.models import EMAIL_DRAFTS, GMAIL_ACCOUNTS, JOB_APPLICATIONS, RESUMES
from app.schemas.schemas import (
    ApplicationResponse,
    ApproveSendRequest,
    DraftUpdateRequest,
    SwitchResumeRequest,
)
from app.services.email_quality import (
    ensure_signature_in_body,
    render_safe_html_email,
    run_email_quality_checks,
)
from app.services.gmail_service import send_gmail_message
from app.services.pdf_service import read_resume_bytes

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/applications", tags=["Email Drafts & Sending"])

EMAIL_VALIDATOR = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _load_app(db: Database, application_id: int, user_id: int) -> dict[str, Any]:
    app_doc = db[JOB_APPLICATIONS].find_one({"id": application_id, "user_id": user_id})
    if not app_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    return app_doc


@router.put("/{application_id}/draft", response_model=ApplicationResponse)
def update_draft(
    application_id: int,
    payload: DraftUpdateRequest,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    app_doc = _load_app(db, application_id, user["id"])
    draft = db[EMAIL_DRAFTS].find_one({"application_id": application_id}, sort=[("id", DESCENDING)])
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No email draft found for this application.")

    app_updates: dict[str, Any] = {"updated_at": utcnow()}
    draft_updates: dict[str, Any] = {"updated_at": utcnow()}

    if payload.recipient_email is not None:
        rec = payload.recipient_email.strip()
        if rec and not EMAIL_VALIDATOR.fullmatch(rec):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid recipient email address.")
        app_updates["recipient_email"] = rec or None

    if payload.sender_email is not None:
        app_updates["sender_email"] = payload.sender_email.strip() or None

    subject = draft["subject"]
    body_text = draft["body_text"]
    if payload.subject is not None:
        subject = payload.subject.strip()
        draft_updates["subject"] = subject
    if payload.body_text is not None:
        body_text = ensure_signature_in_body(payload.body_text.strip(), user)
        draft_updates["body_text"] = body_text
        draft_updates["body_html"] = render_safe_html_email(body_text, user)

    recipient_email = app_updates.get("recipient_email", app_doc.get("recipient_email"))
    quality = run_email_quality_checks(
        subject=subject,
        body_text=body_text,
        company_name=app_doc.get("company_name"),
        job_title=app_doc.get("job_title"),
        recipient_email=recipient_email,
        user=user,
        has_resume_attachment=bool(draft.get("attachment_resume_id")),
    )
    draft_updates["quality_checks"] = quality
    draft_updates["word_count"] = quality["word_count"]

    db[EMAIL_DRAFTS].update_one({"id": draft["id"]}, {"$set": draft_updates})
    db[JOB_APPLICATIONS].update_one({"id": application_id}, {"$set": app_updates})
    return serialize_application(_load_app(db, application_id, user["id"]), db)


@router.post("/{application_id}/switch-resume", response_model=ApplicationResponse)
def switch_resume(
    application_id: int,
    payload: SwitchResumeRequest,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    app_doc = _load_app(db, application_id, user["id"])
    resume = db[RESUMES].find_one({"id": payload.resume_id, "user_id": user["id"]})
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected resume not found.")

    app_updates: dict[str, Any] = {
        "selected_resume_id": resume["id"],
        "selected_resume_type": resume["resume_type"],
        "role_category": resume["resume_type"],
        "needs_resume_confirmation": False,
        "selection_reason": f"Manually switched to {resume['label']} ({resume['filename']}).",
        "updated_at": utcnow(),
    }

    draft = db[EMAIL_DRAFTS].find_one({"application_id": application_id}, sort=[("id", DESCENDING)])
    if payload.regenerate_draft:
        state = {
            "user_profile": {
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
            },
            "extracted_job": app_doc.get("extracted_payload") or {
                "company_name": app_doc.get("company_name"),
                "job_title": app_doc.get("job_title"),
                "required_skills": app_doc.get("required_skills"),
                "job_description": app_doc.get("job_description"),
                "job_location": app_doc.get("job_location"),
            },
            "resume_selection": {
                "selected_resume_id": resume["id"],
                "selected_resume_type": resume["resume_type"],
                "matched_ai_skills": (app_doc.get("resume_analysis") or {}).get("matched_ai_skills", []),
                "matched_software_skills": (app_doc.get("resume_analysis") or {}).get("matched_software_skills", []),
                "relevant_projects": (resume.get("parsed_metadata") or {}).get("projects", [])[:3],
            },
            "email_research": {"preferred_email": app_doc.get("recipient_email")},
            "resumes": [{
                "id": resume["id"],
                "resume_type": resume["resume_type"],
                "filename": resume["filename"],
                "extracted_text": resume.get("extracted_text", ""),
                "parsed_metadata": resume.get("parsed_metadata") or {},
            }],
            "agent_trace": app_doc.get("agent_trace") or [],
            "warnings": [],
            "quality_retries": 0,
        }
        gen = email_generation_node(state)
        gd = gen["email_draft"]
        if draft:
            db[EMAIL_DRAFTS].update_one(
                {"id": draft["id"]},
                {"$set": {
                    "subject": gd["subject"],
                    "body_text": gd["body_text"],
                    "body_html": gd["body_html"],
                    "word_count": gd["word_count"],
                    "quality_checks": gd["quality_checks"],
                    "generation_provider": gd["provider"],
                    "attachment_resume_id": resume["id"],
                    "updated_at": utcnow(),
                }},
            )
        app_updates["agent_trace"] = gen["agent_trace"]
    elif draft:
        db[EMAIL_DRAFTS].update_one(
            {"id": draft["id"]},
            {"$set": {"attachment_resume_id": resume["id"], "updated_at": utcnow()}},
        )

    db[JOB_APPLICATIONS].update_one({"id": application_id}, {"$set": app_updates})
    return serialize_application(_load_app(db, application_id, user["id"]), db)


@router.post("/{application_id}/regenerate", response_model=ApplicationResponse)
def regenerate_email(
    application_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    app_doc = _load_app(db, application_id, user["id"])
    if not app_doc.get("selected_resume_id"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please select a resume first.")
    return switch_resume(
        application_id=application_id,
        payload=SwitchResumeRequest(resume_id=app_doc["selected_resume_id"], regenerate_draft=True),
        user=user,
        db=db,
    )


@router.post("/{application_id}/cancel", response_model=ApplicationResponse)
def cancel_application(
    application_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    _load_app(db, application_id, user["id"])
    db[JOB_APPLICATIONS].update_one(
        {"id": application_id},
        {"$set": {"application_status": "Cancelled", "updated_at": utcnow()}},
    )
    return serialize_application(_load_app(db, application_id, user["id"]), db)


@router.post("/{application_id}/approve-send")
def approve_and_send_email(
    application_id: int,
    payload: ApproveSendRequest,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Explicitly approve and send the actual email via Gmail API with the selected resume attached."""
    if not payload.explicit_approval:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user approval is required before sending any email.",
        )

    app_doc = _load_app(db, application_id, user["id"])
    if app_doc.get("application_status") == "Sent" and not payload.allow_duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This application has already been sent. Duplicate sending is blocked to protect your reputation.",
        )

    dup = _find_duplicate(db, user["id"], app_doc)
    if dup and dup.get("already_sent") and not payload.allow_duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Duplicate detected: you already sent an application to {dup['company_name']} "
                f"for {dup['job_title']}. Confirm allow_duplicate only if intentional."
            ),
        )

    draft = db[EMAIL_DRAFTS].find_one({"application_id": application_id}, sort=[("id", DESCENDING)])
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No email draft available.")

    recipient_email = payload.recipient_email.strip() if payload.recipient_email is not None else app_doc.get("recipient_email")
    subject = payload.subject.strip() if payload.subject is not None else draft["subject"]
    body_text = ensure_signature_in_body(payload.body_text.strip(), user) if payload.body_text is not None else draft["body_text"]
    body_html = render_safe_html_email(body_text, user) if payload.body_text is not None else draft["body_html"]
    resume_id = payload.resume_id if payload.resume_id is not None else (draft.get("attachment_resume_id") or app_doc.get("selected_resume_id"))

    if not recipient_email or not EMAIL_VALIDATOR.fullmatch(recipient_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A verified recipient email address is required before sending.",
        )

    # Resolve sender Gmail account
    account = None
    if payload.sender_account_id:
        account = db[GMAIL_ACCOUNTS].find_one({"id": payload.sender_account_id, "user_id": user["id"]})
    elif payload.sender_email:
        account = db[GMAIL_ACCOUNTS].find_one({"email_address": payload.sender_email.lower(), "user_id": user["id"]})
    else:
        account = db[GMAIL_ACCOUNTS].find_one(
            {"user_id": user["id"], "connection_status": "connected"},
            sort=[("is_default", DESCENDING)],
        )

    if not account:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "No Gmail account is connected. Go to Gmail Settings and connect your Gmail account "
                "using Google OAuth 2.0 before sending."
            ),
        )

    resume = db[RESUMES].find_one({"id": resume_id, "user_id": user["id"]}) if resume_id else None
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected resume PDF is required as an attachment before sending.",
        )

    now = datetime.now(timezone.utc)
    db[EMAIL_DRAFTS].update_one(
        {"id": draft["id"]},
        {"$set": {
            "subject": subject,
            "body_text": body_text,
            "body_html": body_html,
            "attachment_resume_id": resume["id"],
            "approved_at": now,
            "updated_at": now,
        }},
    )
    db[JOB_APPLICATIONS].update_one(
        {"id": application_id},
        {"$set": {
            "recipient_email": recipient_email,
            "sender_email": account["email_address"],
            "selected_resume_id": resume["id"],
            "updated_at": now,
        }},
    )

    try:
        resume_bytes = read_resume_bytes(db, resume)
        send_res = send_gmail_message(
            encrypted_refresh_token=account["encrypted_refresh_token"],
            sender_email=account["email_address"],
            sender_name=user["name"],
            recipient_email=recipient_email,
            subject=subject,
            body_text=body_text,
            body_html=body_html,
            attachment_filename=resume["filename"],
            attachment_bytes=resume_bytes,
        )
    except Exception as exc:
        logger.exception("Gmail send failed for application %s", application_id)
        db[EMAIL_DRAFTS].update_one(
            {"id": draft["id"]},
            {"$set": {"sending_status": "failed", "error_message": str(exc), "updated_at": utcnow()}},
        )
        db[JOB_APPLICATIONS].update_one(
            {"id": application_id},
            {"$set": {"application_status": "Failed", "updated_at": utcnow()}},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gmail API failed to send the email: {exc}",
        )

    gmail_msg_id = send_res.get("gmail_message_id")
    gmail_thread_id = send_res.get("gmail_thread_id")
    next_fu = now + timedelta(days=int(user.get("follow_up_after_days") or settings.FOLLOW_UP_AFTER_DAYS))

    db[EMAIL_DRAFTS].update_one(
        {"id": draft["id"]},
        {"$set": {
            "gmail_message_id": gmail_msg_id,
            "gmail_thread_id": gmail_thread_id,
            "sending_status": "sent",
            "sent_at": now,
            "error_message": None,
            "updated_at": now,
        }},
    )
    db[JOB_APPLICATIONS].update_one(
        {"id": application_id},
        {"$set": {
            "application_status": "Sent",
            "follow_up_status": "none",
            "next_follow_up_at": next_fu,
            "updated_at": now,
        }},
    )

    return {
        "sent": True,
        "gmail_message_id": gmail_msg_id,
        "recipient_email": recipient_email,
        "sender_email": account["email_address"],
        "sent_at": now.isoformat(),
        "application": serialize_application(_load_app(db, application_id, user["id"]), db),
    }
