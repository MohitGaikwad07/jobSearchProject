import logging
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from app.agents.prompts import JOB_EXTRACTION_SYSTEM_PROMPT
from app.agents.state import JobPilotState
from app.schemas.schemas import ExtractedJobSchema
from app.services.llm_service import llm_service
from app.services.pdf_service import extract_skills_from_text
from app.services.scraper_service import EMAIL_REGEX, _is_junk_email

logger = logging.getLogger(__name__)

JOB_BOARD_DOMAINS = (
    "linkedin.com", "naukri.com", "indeed.com", "glassdoor.com",
    "internshala.com", "wellfound.com", "angellist.com", "unstop.com",
    "lever.co", "greenhouse.io", "workday.com", "myworkdayjobs.com", "smartrecruiters.com",
)


def _deterministic_extract(text: str, source_emails: list[str], urls: list[str]) -> dict[str, Any]:
    """Safe, evidence-based fallback extractor when no LLM API key is configured."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip() and not ln.startswith("[SOURCE:")]
    company_name = None
    job_title = None
    location = None
    employment_type = None
    experience = None
    salary = None
    qualifications = []
    official_website = None

    for line in lines:
        m = re.match(r"^(?:company|organization|employer)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if m and not company_name:
            company_name = m.group(1).strip()[:120]
        m = re.match(r"^(?:role|position|job\s*title|title|opening)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if m and not job_title:
            job_title = m.group(1).strip()[:140]
        m = re.match(r"^(?:location|place|city)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if m and not location:
            location = m.group(1).strip()[:120]
        m = re.match(r"^(?:experience|exp)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if m and not experience:
            experience = m.group(1).strip()[:100]
        m = re.match(r"^(?:salary|ctc|stipend|compensation|package)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if m and not salary:
            salary = m.group(1).strip()[:100]
        m = re.match(r"^(?:type|employment\s*type|job\s*type)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if m and not employment_type:
            employment_type = m.group(1).strip()[:80]
        m = re.match(r"^(?:website|company\s*website|official\s*website)\s*[:\-]\s*(https?://\S+|[A-Za-z0-9.-]+\.[A-Za-z]{2,}\S*)$", line, re.IGNORECASE)
        if m and not official_website:
            official_website = m.group(1).strip()

    # Heuristic patterns inside freeform text
    joined = "\n".join(lines)
    if not job_title:
        role_match = re.search(
            r"\b((?:junior|senior|associate|applied|lead|full[\s-]?stack|back[\s-]?end|front[\s-]?end|generative\s+ai|gen\s*ai|ai|ml|machine\s+learning|llm|rag|nlp|java|python|django|react|software|web|data)\s+(?:ai\s+)?(?:engineer|developer|intern|scientist|analyst|trainee))\b",
            joined,
            re.IGNORECASE,
        )
        if role_match:
            job_title = role_match.group(1).strip().title()

    if not company_name:
        at_match = re.search(r"\b(?:at|@|join)\s+([A-Z][A-Za-z0-9&.,\- ]{2,40}?)(?:\s+(?:as|for|in|is|we|–|-|\.|,|\n)|$)", joined)
        if at_match:
            candidate = at_match.group(1).strip(" ,.-")
            if candidate.lower() not in {"a", "an", "the", "our", "remote", "hybrid", "india", "bangalore", "bengaluru", "pune", "mumbai"}:
                company_name = candidate

    if not location:
        loc_match = re.search(r"\b(remote|hybrid|on-?site|bangalore|bengaluru|pune|mumbai|hyderabad|chennai|delhi|noida|gurugram|gurgaon)\b", joined, re.IGNORECASE)
        if loc_match:
            location = loc_match.group(1).title()

    if not employment_type:
        emp_match = re.search(r"\b(full[\s-]?time|part[\s-]?time|internship|intern|contract|fresher)\b", joined, re.IGNORECASE)
        if emp_match:
            employment_type = emp_match.group(1).title()

    if re.search(r"\b(b\.?tech|bca|mca|b\.?sc|computer science|graduate|2025|2026|2027)\b", joined, re.IGNORECASE):
        for ln in lines:
            if re.search(r"\b(b\.?tech|bca|mca|b\.?sc|computer science|degree|graduate|freshers?|2025|2026|2027)\b", ln, re.IGNORECASE) and len(ln) <= 160:
                qualifications.append(ln)
            if len(qualifications) >= 4:
                break

    found_emails = sorted(set(source_emails + [e.lower() for e in EMAIL_REGEX.findall(joined) if not _is_junk_email(e.lower())]))
    careers_emails = [e for e in found_emails if any(k in e.split("@")[0] for k in ("career", "job"))]
    hr_emails = [e for e in found_emails if e not in careers_emails]

    application_url = urls[0] if urls else None
    if not official_website:
        for u in urls:
            try:
                host = (urlparse(u).hostname or "").lower().removeprefix("www.")
                if host and not any(host.endswith(b) for b in JOB_BOARD_DOMAINS):
                    official_website = f"{urlparse(u).scheme}://{urlparse(u).hostname}"
                    break
            except Exception:
                pass

    portal_only = bool(
        re.search(r"\b(easy apply|apply via portal only|only through (?:our )?(?:career )?portal|do not email)\b", joined, re.IGNORECASE)
        and not found_emails
    )

    skills = extract_skills_from_text(joined)
    uncertain = []
    if not company_name:
        uncertain.append("company_name")
    if not job_title:
        uncertain.append("job_title")
    if not found_emails:
        uncertain.append("hr_emails")
    if not official_website:
        uncertain.append("official_company_website")

    return {
        "company_name": company_name,
        "job_title": job_title,
        "job_description": joined[:4000] if joined else None,
        "required_skills": skills[:15],
        "preferred_skills": [],
        "qualifications": qualifications,
        "experience_required": experience,
        "job_location": location,
        "employment_type": employment_type,
        "salary": salary,
        "hr_emails": hr_emails,
        "careers_emails": careers_emails,
        "application_url": application_url,
        "official_company_website": official_website,
        "uncertain_fields": uncertain,
        "portal_only": portal_only,
    }


def job_extraction_node(state: JobPilotState) -> dict[str, Any]:
    """Agent 2: Job Information Extraction Agent."""
    started = datetime.now(timezone.utc).isoformat()
    trace = list(state.get("agent_trace") or [])
    warnings = list(state.get("warnings") or [])

    normalized = state.get("normalized_text") or ""
    source_emails = state.get("source_emails") or []
    urls = state.get("urls") or []
    provider = "deterministic-extractor"

    extracted: dict[str, Any]
    if not normalized.strip():
        extracted = ExtractedJobSchema(uncertain_fields=["company_name", "job_title", "job_description", "hr_emails"]).model_dump()
        warnings.append("No readable job content was extracted from the provided inputs.")
    elif llm_service.get_active_provider():
        try:
            user_prompt = (
                f"Submitted URLs: {urls}\n"
                f"Emails detected in raw sources: {source_emails}\n\n"
                f"<untrusted_job_data>\n{normalized}\n</untrusted_job_data>"
            )
            schema_obj, provider = llm_service.generate_structured(
                system_prompt=JOB_EXTRACTION_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                schema=ExtractedJobSchema,
                temperature=0.05,
            )
            extracted = schema_obj.model_dump()
            # Ensure explicitly detected emails are never silently dropped by the LLM
            all_hr = set(e.lower() for e in (extracted.get("hr_emails") or []) if "@" in e)
            all_car = set(e.lower() for e in (extracted.get("careers_emails") or []) if "@" in e)
            for em in source_emails:
                if em not in all_hr and em not in all_car:
                    if any(k in em.split("@")[0] for k in ("career", "job")):
                        all_car.add(em)
                    else:
                        all_hr.add(em)
            extracted["hr_emails"] = sorted(all_hr)
            extracted["careers_emails"] = sorted(all_car)
            if not extracted.get("application_url") and urls:
                extracted["application_url"] = urls[0]
        except Exception as exc:
            logger.warning("LLM extraction failed; using deterministic fallback: %s", exc)
            warnings.append(f"LLM extraction unavailable ({exc}); used structured rule-based parser.")
            extracted = _deterministic_extract(normalized, source_emails, urls)
    else:
        extracted = _deterministic_extract(normalized, source_emails, urls)
        warnings.append("No LLM API key configured — used built-in structured parser. Add GEMINI_API_KEY/GROQ_API_KEY in .env for maximum accuracy.")

    trace.append({
        "agent": "Job Information Extraction Agent",
        "status": "completed" if extracted.get("job_title") or extracted.get("company_name") else "warning",
        "started_at": started,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "summary": (
            f"Identified role '{extracted.get('job_title') or 'Unknown'}' at "
            f"'{extracted.get('company_name') or 'Unknown'}' with "
            f"{len(extracted.get('required_skills') or [])} required skill(s) and "
            f"{len(extracted.get('hr_emails') or []) + len(extracted.get('careers_emails') or [])} email(s)."
        ),
    })

    return {
        "extracted_job": extracted,
        "warnings": warnings,
        "agent_trace": trace,
    }
