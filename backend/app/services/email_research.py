import logging
import re
from typing import Any
from urllib.parse import urljoin

from app.services.scraper_service import EMAIL_REGEX, _is_junk_email, extract_domain, fetch_url_content

logger = logging.getLogger(__name__)

RECRUIT_LOCAL_PREFIXES = ("careers", "career", "jobs", "job", "hr", "talent", "recruiting", "recruitment", "hiring", "people")
GENERAL_LOCAL_PREFIXES = ("info", "contact", "hello", "connect", "team", "admin", "office")
NON_HIRING_PREFIXES = ("noreply", "no-reply", "donotreply", "support", "billing", "sales", "privacy", "legal", "security", "press")
PUBLIC_MAIL_DOMAINS = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "proton.me", "icloud.com"}


def classify_email(email: str, company_domain: str = "", source: str = "job_description") -> dict[str, Any]:
    clean = (email or "").strip().lower()
    if not clean or "@" not in clean:
        return {"email": clean, "category": "invalid", "confidence": 0.0, "domain_matches_company": False, "source": source, "reason": "Invalid email format"}

    local, domain = clean.split("@", 1)
    domain_matches = False
    if company_domain:
        cd = company_domain.lower().removeprefix("www.")
        domain_matches = domain == cd or domain.endswith("." + cd) or cd.endswith("." + domain)

    if any(local.startswith(p) for p in NON_HIRING_PREFIXES):
        return {
            "email": clean,
            "category": "non_hiring",
            "confidence": 0.05,
            "domain_matches_company": domain_matches,
            "source": source,
            "reason": "Automated/non-hiring mailbox (avoid sending applications here).",
        }

    is_recruit = any(p in local for p in RECRUIT_LOCAL_PREFIXES)
    is_general = any(local == p or local.startswith(p + ".") for p in GENERAL_LOCAL_PREFIXES)

    base_conf = 0.45
    if source == "job_description":
        base_conf = 0.72
    elif source == "official_careers_page":
        base_conf = 0.78
    elif source == "official_contact_page":
        base_conf = 0.62

    if is_recruit:
        category = "careers" if ("career" in local or "job" in local) else "hr"
        conf = min(0.98, base_conf + (0.20 if domain_matches else 0.08))
        reason = f"Explicit {category.upper()} / recruitment address" + (" matching company domain." if domain_matches else ".")
    elif is_general:
        category = "general"
        conf = min(0.75, base_conf + (0.05 if domain_matches else -0.1))
        reason = "General company contact email (use only if no dedicated HR/careers email exists)."
    elif domain in PUBLIC_MAIL_DOMAINS:
        category = "external_personal"
        conf = 0.55 if source == "job_description" else 0.25
        reason = "Public email domain — verify this recruiter belongs to the company before sending."
    else:
        category = "hr" if source == "job_description" else "other"
        conf = min(0.85, base_conf + (0.12 if domain_matches else -0.15))
        reason = "Named/company email found in source" + (" matching official domain." if domain_matches else " (domain mismatch — verify carefully).")

    return {
        "email": clean,
        "category": category,
        "confidence": round(conf, 2),
        "domain_matches_company": domain_matches,
        "source": source,
        "reason": reason,
    }


def research_company_emails(
    company_name: str | None,
    official_website: str | None,
    extracted_emails: list[str],
    job_url: str | None = None,
    related_links: list[str] | None = None,
) -> dict[str, Any]:
    """
    Verify extracted emails and, if none are reliable, inspect publicly accessible
    official careers/contact pages. NEVER invents or guesses email addresses.
    """
    company_domain = extract_domain(official_website or "")
    if not company_domain and job_url:
        jd = extract_domain(job_url)
        job_boards = ("linkedin.com", "naukri.com", "indeed.com", "glassdoor.com", "internshala.com", "wellfound.com", "lever.co", "greenhouse.io", "workday.com", "myworkdayjobs.com")
        if jd and not any(jd.endswith(b) for b in job_boards):
            company_domain = jd

    candidates_map: dict[str, dict[str, Any]] = {}
    evidence_log: list[str] = []

    for email in extracted_emails:
        clean = (email or "").strip().lower()
        if not EMAIL_REGEX.fullmatch(clean) or _is_junk_email(clean):
            continue
        info = classify_email(clean, company_domain=company_domain, source="job_description")
        candidates_map[clean] = info
        evidence_log.append(f"Found {clean} in submitted job posting ({info['category']}).")

    # Crawl official website careers / contact pages only if we don't yet have a high-confidence recruit email
    has_strong = any(c["category"] in {"hr", "careers"} and c["confidence"] >= 0.78 for c in candidates_map.values())
    if not has_strong and official_website:
        base = official_website if official_website.startswith(("http://", "https://")) else f"https://{official_website}"
        pages_to_check = [base]
        for sub in ("/careers", "/jobs", "/contact", "/contact-us"):
            pages_to_check.append(urljoin(base.rstrip("/") + "/", sub.lstrip("/")))
        for link in (related_links or [])[:4]:
            if extract_domain(link) == company_domain and link not in pages_to_check:
                pages_to_check.append(link)

        for page_url in pages_to_check[:4]:
            res = fetch_url_content(page_url, use_playwright_fallback=False)
            if res["status"] != "success":
                continue
            source_tag = "official_careers_page" if any(k in page_url.lower() for k in ("career", "job")) else "official_contact_page"
            for em in res.get("emails", []):
                if em not in candidates_map and not _is_junk_email(em):
                    info = classify_email(em, company_domain=company_domain, source=source_tag)
                    candidates_map[em] = info
                    evidence_log.append(f"Verified {em} on official page: {page_url}")

    # Rank candidates, excluding non_hiring unless nothing else exists
    all_candidates = sorted(
        candidates_map.values(),
        key=lambda c: (c["category"] != "non_hiring", c["category"] in {"careers", "hr"}, c["domain_matches_company"], c["confidence"]),
        reverse=True,
    )

    selectable = [c for c in all_candidates if c["category"] != "non_hiring"]
    preferred = selectable[0] if selectable else None

    if preferred:
        status = "verified" if preferred["confidence"] >= 0.75 else "needs_review"
        summary = (
            f"Selected {preferred['email']} ({preferred['reason']}) "
            f"Source: {preferred['source']}."
        )
    else:
        status = "not_found"
        summary = (
            "No reliable HR or careers email address was found in the job info or public company pages. "
            "JobPilot AI never invents email addresses — please enter a verified recipient manually."
        )

    return {
        "preferred_email": preferred["email"] if preferred else None,
        "candidates": all_candidates,
        "verification": {
            "status": status,
            "company_domain": company_domain or None,
            "summary": summary,
            "evidence": evidence_log,
            "multiple_found": len(selectable) > 1,
        },
    }
