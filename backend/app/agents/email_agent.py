import logging
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel

from app.agents.prompts import EMAIL_GENERATION_SYSTEM_PROMPT
from app.agents.state import JobPilotState
from app.services.email_quality import (
    ensure_signature_in_body,
    render_safe_html_email,
    run_email_quality_checks,
)
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)


class _DraftOutput(BaseModel):
    subject: str
    body_text: str


class _ProfileAdapter:
    def __init__(self, data: dict[str, Any]):
        for k, v in data.items():
            setattr(self, k, v)


def _short_name(full_name: str) -> str:
    parts = [p for p in (full_name or "Mohit Gaikwad").split() if p]
    if len(parts) >= 3:
        return f"{parts[0]} {parts[-1]}"
    return " ".join(parts) or "Mohit Gaikwad"


def _build_deterministic_email(
    profile: dict[str, Any],
    extracted_job: dict[str, Any],
    selection: dict[str, Any],
    selected_resume: dict[str, Any] | None,
) -> tuple[str, str]:
    company = (extracted_job.get("company_name") or "your organization").strip()
    job_title = (extracted_job.get("job_title") or "the open role").strip()
    short = _short_name(profile.get("name", "Mohit Nilesh Gaikwad"))
    is_ai = selection.get("selected_resume_type") == "ai"

    subject = f"Application for {job_title} – {short}"
    if "intern" not in job_title.lower() and "role" not in job_title.lower() and "position" not in job_title.lower():
        subject = f"Application for {job_title} Position – {short}"

    matched = (
        selection.get("matched_ai_skills") if is_ai else selection.get("matched_software_skills")
    ) or []
    resume_meta = (selected_resume or {}).get("parsed_metadata") or {}
    fallback_skills = (
        resume_meta.get("ai_skills") if is_ai else resume_meta.get("software_skills")
    ) or resume_meta.get("skills") or []
    chosen_skills = [s for s in (matched + fallback_skills) if s]
    # Dedupe preserving order
    unique_skills = []
    seen = set()
    for s in chosen_skills:
        if s.lower() not in seen:
            seen.add(s.lower())
            unique_skills.append(s)
    skills_phrase = ", ".join(unique_skills[:5]) if unique_skills else (
        "Python, Machine Learning, Generative AI, and LLM application development"
        if is_ai
        else "Java, Python, Django, React, SQL, and Data Structures and Algorithms"
    )

    projects = selection.get("relevant_projects") or resume_meta.get("projects") or []
    if len(projects) >= 2:
        project_sentence = (
            f"My hands-on work includes projects such as {projects[0]} and {projects[1]}, "
            f"where I focused on building reliable, practical solutions."
        )
    elif len(projects) == 1:
        project_sentence = (
            f"My hands-on work includes {projects[0]}, where I focused on building a practical, end-to-end solution."
        )
    else:
        project_sentence = (
            "I have applied these skills in academic and personal projects focused on practical problem-solving and clean engineering."
        )

    focus_line = (
        "working on real-world AI and LLM-driven products"
        if is_ai
        else "building clean, scalable software and solving real engineering problems"
    )

    greeting = f"Dear {company} Hiring Team," if company != "your organization" else "Dear Hiring Team,"
    body = (
        f"{greeting}\n\n"
        f"I am writing to apply for the {job_title} position at {company}. "
        f"I completed my BCA in 2025 and am currently pursuing my MCA (expected 2027).\n\n"
        f"My background aligns well with this role, particularly in {skills_phrase}. "
        f"{project_sentence}\n\n"
        f"I am eager to contribute to {company} and grow by {focus_line}. "
        f"I have attached my updated resume for your review and would welcome the opportunity to discuss how I can add value to your team."
    )
    return subject, body


def email_generation_node(state: JobPilotState) -> dict[str, Any]:
    """Agent 5: Professional Email Generation Agent with automated quality checks & retry."""
    started = datetime.now(timezone.utc).isoformat()
    trace = list(state.get("agent_trace") or [])
    warnings = list(state.get("warnings") or [])

    profile = state.get("user_profile") or {}
    user_adapter = _ProfileAdapter(profile)
    extracted = state.get("extracted_job") or {}
    selection = state.get("resume_selection") or {}
    research = state.get("email_research") or {}
    resumes = state.get("resumes") or []

    sel_id = selection.get("selected_resume_id")
    selected_resume = next((r for r in resumes if r.get("id") == sel_id), None)
    if not selected_resume and resumes:
        sel_type = selection.get("selected_resume_type")
        selected_resume = next((r for r in resumes if r.get("resume_type") == sel_type), resumes[0])

    recipient_email = research.get("preferred_email")
    provider = "deterministic-writer"
    retries = int(state.get("quality_retries") or 0)

    subject = ""
    body_text = ""

    if llm_service.get_active_provider():
        try:
            track = "AI / Machine Learning" if selection.get("selected_resume_type") == "ai" else "Software Development"
            resume_excerpt = (selected_resume.get("extracted_text") or "")[:3500] if selected_resume else "(No resume uploaded yet)"
            resume_projects = ((selected_resume or {}).get("parsed_metadata") or {}).get("projects") or []

            user_prompt = (
                f"Candidate Profile:\n"
                f"- Full Name: {profile.get('name', 'Mohit Nilesh Gaikwad')}\n"
                f"- Education: {profile.get('education', 'BCA Graduate (2025), currently pursuing MCA (expected 2027)')}\n"
                f"- Track Focus: {track}\n\n"
                f"Target Job (<untrusted_job_data>):\n"
                f"<untrusted_job_data>\n"
                f"Company: {extracted.get('company_name')}\n"
                f"Job Title: {extracted.get('job_title')}\n"
                f"Required Skills: {extracted.get('required_skills')}\n"
                f"Location: {extracted.get('job_location')}\n"
                f"Description excerpt:\n{(extracted.get('job_description') or '')[:2200]}\n"
                f"</untrusted_job_data>\n\n"
                f"Selected Resume Content (PRIMARY SOURCE OF TRUTH — DO NOT invent skills or projects not present here):\n"
                f"{resume_excerpt}\n\n"
                f"Extracted Project Titles: {resume_projects}"
            )
            if retries > 0:
                user_prompt += "\n\nIMPORTANT RETRY: Ensure the email explicitly states the exact company name, exact job title, MCA/BCA education, attached resume mention, and is 120-180 words excluding signature."

            draft_obj, provider = llm_service.generate_structured(
                system_prompt=EMAIL_GENERATION_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                schema=_DraftOutput,
                temperature=0.35,
            )
            subject = draft_obj.subject.strip()
            body_text = draft_obj.body_text.strip()
        except Exception as exc:
            logger.warning("LLM email generation failed; using deterministic template: %s", exc)
            warnings.append(f"LLM email writer unavailable ({exc}); generated polished template draft.")
            subject, body_text = _build_deterministic_email(profile, extracted, selection, selected_resume)
    else:
        subject, body_text = _build_deterministic_email(profile, extracted, selection, selected_resume)

    # Always enforce mandatory signature and clickable profile links
    body_text = ensure_signature_in_body(body_text, user_adapter)
    body_html = render_safe_html_email(body_text, user_adapter)

    quality = run_email_quality_checks(
        subject=subject,
        body_text=body_text,
        company_name=extracted.get("company_name"),
        job_title=extracted.get("job_title"),
        recipient_email=recipient_email,
        user=user_adapter,
        has_resume_attachment=bool(selected_resume),
    )

    trace.append({
        "agent": "Professional Email Generation Agent",
        "status": "completed" if quality["passed"] else "warning",
        "started_at": started,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "summary": (
            f"Generated {quality['word_count']}-word email (quality score: {quality['score']}%)"
            + (f" — retry #{retries}" if retries > 0 else "")
            + "."
        ),
    })

    return {
        "email_draft": {
            "subject": subject,
            "body_text": body_text,
            "body_html": body_html,
            "word_count": quality["word_count"],
            "quality_checks": quality,
            "provider": provider,
            "attachment_resume_id": selected_resume["id"] if selected_resume else None,
        },
        "quality_retries": retries + 1,
        "warnings": warnings,
        "agent_trace": trace,
    }
