from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, EmailStr, Field


# ---------- Profile ----------

class ProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=160)
    email: Optional[str] = None
    education: Optional[str] = None
    education_details: Optional[list[dict[str, Any]]] = None
    graduation_year: Optional[int] = Field(None, ge=2000, le=2040)
    headline: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    skills: Optional[list[str]] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    leetcode_url: Optional[str] = None
    signature_template: Optional[str] = None
    follow_up_after_days: Optional[int] = Field(None, ge=1, le=60)


class ProfileResponse(BaseModel):
    id: int
    name: str
    email: str
    education: str
    education_details: list[dict[str, Any]] = []
    graduation_year: Optional[int] = None
    headline: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    skills: list[str] = []
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    leetcode_url: Optional[str] = None
    signature_template: Optional[str] = None
    follow_up_after_days: int = 7

    model_config = {"from_attributes": True}


# ---------- Gmail ----------

class GmailAccountResponse(BaseModel):
    id: int
    email_address: str
    display_name: Optional[str] = None
    connection_status: str
    is_default: bool
    scopes: list[str] = []
    last_verified_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Resume ----------

class ResumeResponse(BaseModel):
    id: int
    resume_type: str
    label: str
    filename: str
    file_size_bytes: int
    page_count: int
    extracted_text: str
    parsed_metadata: dict[str, Any] = {}
    uploaded_at: datetime

    model_config = {"from_attributes": True}


# ---------- Structured Agent Schemas ----------

class ExtractedJobSchema(BaseModel):
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    job_description: Optional[str] = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    qualifications: list[str] = Field(default_factory=list)
    experience_required: Optional[str] = None
    job_location: Optional[str] = None
    employment_type: Optional[str] = None
    salary: Optional[str] = None
    hr_emails: list[str] = Field(default_factory=list)
    careers_emails: list[str] = Field(default_factory=list)
    application_url: Optional[str] = None
    official_company_website: Optional[str] = None
    uncertain_fields: list[str] = Field(default_factory=list)
    portal_only: bool = False


class ResumeSelectionSchema(BaseModel):
    selected_resume: Literal["AI Resume", "Software Developer Resume"]
    selected_resume_type: Literal["ai", "software"]
    ai_resume_score: float = Field(ge=0, le=100)
    software_resume_score: float = Field(ge=0, le=100)
    reason: str
    matched_ai_skills: list[str] = Field(default_factory=list)
    matched_software_skills: list[str] = Field(default_factory=list)
    relevant_projects: list[str] = Field(default_factory=list)
    needs_user_confirmation: bool = False


class EmailCandidateSchema(BaseModel):
    email: str
    category: str  # hr | careers | recruitment | general | unknown
    source: str
    confidence: float = Field(ge=0, le=1)
    domain_matches_company: bool = False
    reason: str = ""


class GeneratedEmailSchema(BaseModel):
    subject: str
    body_text: str
    body_html: str
    word_count: int = 0
    quality_checks: dict[str, Any] = Field(default_factory=dict)
    provider: str = "deterministic"


# ---------- Email Draft & Approval ----------

class EmailDraftResponse(BaseModel):
    id: int
    application_id: int
    subject: str
    body_html: str
    body_text: str
    attachment_resume_id: Optional[int] = None
    quality_checks: dict[str, Any] = {}
    word_count: int = 0
    generation_provider: Optional[str] = None
    approved_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    gmail_message_id: Optional[str] = None
    sending_status: str
    error_message: Optional[str] = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class DraftUpdateRequest(BaseModel):
    subject: Optional[str] = Field(None, max_length=500)
    body_text: Optional[str] = None
    recipient_email: Optional[str] = None
    sender_email: Optional[str] = None


class SwitchResumeRequest(BaseModel):
    resume_id: int
    regenerate_draft: bool = True


class ApproveSendRequest(BaseModel):
    explicit_approval: bool = False
    sender_account_id: Optional[int] = None
    sender_email: Optional[str] = None
    recipient_email: Optional[str] = None
    subject: Optional[str] = None
    body_text: Optional[str] = None
    resume_id: Optional[int] = None
    allow_duplicate: bool = False


# ---------- Application ----------

class ApplicationUpdateRequest(BaseModel):
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    recipient_email: Optional[str] = None
    sender_email: Optional[str] = None
    application_status: Optional[str] = None
    follow_up_status: Optional[str] = None
    notes: Optional[str] = None


class FollowUpLogResponse(BaseModel):
    id: int
    application_id: int
    attempt_number: int
    subject: str
    body_text: str
    body_html: str
    status: str
    gmail_message_id: Optional[str] = None
    scheduled_for: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ApplicationResponse(BaseModel):
    id: int
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    role_category: str
    job_url: Optional[str] = None
    company_website: Optional[str] = None
    job_description: Optional[str] = None
    required_skills: list[str] = []
    preferred_skills: list[str] = []
    qualifications: list[str] = []
    experience_required: Optional[str] = None
    job_location: Optional[str] = None
    employment_type: Optional[str] = None
    salary: Optional[str] = None
    uncertain_fields: list[str] = []
    source_summary: dict[str, Any] = {}
    recipient_email: Optional[str] = None
    recipient_candidates: list[dict[str, Any]] = []
    recipient_verification: dict[str, Any] = {}
    portal_only: bool = False
    sender_email: Optional[str] = None
    selected_resume_id: Optional[int] = None
    selected_resume_type: Optional[str] = None
    selected_resume_filename: Optional[str] = None
    ai_resume_score: Optional[float] = None
    software_resume_score: Optional[float] = None
    selection_reason: Optional[str] = None
    needs_resume_confirmation: bool = False
    resume_analysis: dict[str, Any] = {}
    application_status: str
    follow_up_status: str
    follow_up_count: int = 0
    next_follow_up_at: Optional[datetime] = None
    agent_trace: list[dict[str, Any]] = []
    notes: Optional[str] = None
    duplicate_warning: Optional[dict[str, Any]] = None
    latest_draft: Optional[EmailDraftResponse] = None
    follow_ups: list[FollowUpLogResponse] = []
    created_at: datetime
    updated_at: datetime


class DashboardStatsResponse(BaseModel):
    total_applications: int
    emails_sent: int
    pending_approval: int
    failed_applications: int
    ai_applications: int
    software_applications: int
    follow_up_due: int
    drafts: int
    recent_applications: list[ApplicationResponse]


# ---------- Auth ----------

class LoginRequest(BaseModel):
    email: EmailStr
    password: str
