from typing import Any, Optional, TypedDict


class JobPilotState(TypedDict, total=False):
    # Inputs
    raw_text: str
    screenshots: list[dict[str, Any]]  # [{"filename", "content_type", "bytes"}]
    urls: list[str]
    user_profile: dict[str, Any]
    resumes: list[dict[str, Any]]  # [{"id", "resume_type", "filename", "extracted_text", "parsed_metadata"}]
    manual_resume_id: Optional[int]

    # Agent 1: Multimodal Input Processing
    normalized_text: str
    source_emails: list[str]
    related_links: list[str]
    source_summary: dict[str, Any]

    # Agent 2: Job Information Extraction
    extracted_job: dict[str, Any]
    multiple_openings_detected: bool
    additional_openings: list[dict[str, Any]]

    # Agent 3: Resume Analysis & Selection
    resume_selection: dict[str, Any]

    # Agent 4: Company Research & Email Verification
    email_research: dict[str, Any]

    # Agent 5: Email Generation & Quality Checks
    email_draft: dict[str, Any]
    quality_retries: int

    # Diagnostics & Trace
    agent_trace: list[dict[str, Any]]
    warnings: list[str]
    errors: list[str]
