from datetime import datetime, timezone
from typing import Any

from app.agents.state import JobPilotState
from app.services.email_research import research_company_emails


def company_research_node(state: JobPilotState) -> dict[str, Any]:
    """Agent 4: Company Research & Email Verification Agent."""
    started = datetime.now(timezone.utc).isoformat()
    trace = list(state.get("agent_trace") or [])
    warnings = list(state.get("warnings") or [])

    extracted = state.get("extracted_job") or {}
    combined_emails = list(
        dict.fromkeys(
            (extracted.get("hr_emails") or [])
            + (extracted.get("careers_emails") or [])
            + (state.get("source_emails") or [])
        )
    )
    urls = state.get("urls") or []
    job_url = extracted.get("application_url") or (urls[0] if urls else None)

    research = research_company_emails(
        company_name=extracted.get("company_name"),
        official_website=extracted.get("official_company_website"),
        extracted_emails=combined_emails,
        job_url=job_url,
        related_links=state.get("related_links") or [],
    )

    if extracted.get("portal_only") and not research.get("preferred_email"):
        warnings.append(
            "This company appears to require applications through an online portal rather than email. "
            "Review the application URL before deciding to email."
        )
    elif not research.get("preferred_email"):
        warnings.append(
            "No verified recruitment email was found. Please provide a valid HR/careers email manually before sending."
        )

    trace.append({
        "agent": "Company Research & Email Verification Agent",
        "status": "completed" if research.get("preferred_email") else "warning",
        "started_at": started,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "summary": research["verification"]["summary"],
    })

    return {
        "email_research": research,
        "warnings": warnings,
        "agent_trace": trace,
    }
