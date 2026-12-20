import html
import re
from typing import Any


DEFAULT_LINKEDIN = "https://www.linkedin.com/in/mohitgaikwad07/"
DEFAULT_GITHUB = "https://github.com/MohitGaikwad07"
DEFAULT_LEETCODE = "https://leetcode.com/u/mohitgaikwad/"
DEFAULT_PHONE = "8999957918"


def _uget(user: Any, key: str, default: str = "") -> str:
    if isinstance(user, dict):
        val = user.get(key)
    else:
        val = getattr(user, key, None)
    return (val or default).strip() if isinstance(val or default, str) else (val if val is not None else default)


def build_signature_text(user: Any) -> str:
    custom = _uget(user, "signature_template", "")
    linkedin = _uget(user, "linkedin_url", DEFAULT_LINKEDIN)
    github = _uget(user, "github_url", DEFAULT_GITHUB)
    leetcode = _uget(user, "leetcode_url", DEFAULT_LEETCODE)
    phone = _uget(user, "phone", DEFAULT_PHONE)
    name = _uget(user, "name", "Mohit Nilesh Gaikwad")
    headline = _uget(user, "headline", "MCA Candidate | BCA Graduate")

    if custom:
        # Ensure all three links and contact number are always present even in a custom template
        sig = custom
        if linkedin and linkedin not in sig:
            sig += f"\nLinkedIn: {linkedin}"
        if github and github not in sig:
            sig += f"\nGitHub: {github}"
        if leetcode and leetcode not in sig:
            sig += f"\nLeetCode: {leetcode}"
        if phone and phone not in sig:
            sig += f"\nContact: {phone}"
        return sig

    return (
        f"Best regards,\n\n"
        f"{name}\n"
        f"{headline}\n\n"
        f"LinkedIn: {linkedin}\n"
        f"GitHub: {github}\n"
        f"LeetCode: {leetcode}\n"
        f"Contact: {phone}"
    )


def render_safe_html_email(body_text: str, user: Any) -> str:
    """
    Safely convert plain-text email body into clean, responsive HTML email with
    strict escaping and clickable LinkedIn, GitHub, and LeetCode links.
    """
    linkedin = _uget(user, "linkedin_url", DEFAULT_LINKEDIN)
    github = _uget(user, "github_url", DEFAULT_GITHUB)
    leetcode = _uget(user, "leetcode_url", DEFAULT_LEETCODE)
    phone = _uget(user, "phone", DEFAULT_PHONE)

    # Escape raw text completely to prevent HTML/XSS injection from untrusted job fields
    escaped = html.escape(body_text or "")

    # Auto-link safe https/http URLs
    def _linkify(match: re.Match) -> str:
        url = match.group(0)
        return f'<a href="{url}" style="color:#4f46e5;text-decoration:underline;" target="_blank" rel="noopener noreferrer">{url}</a>'

    escaped = re.sub(r"https?://[^\s<>&]+", _linkify, escaped)

    # Convert labeled links into clean clickable lines
    escaped = escaped.replace(
        f"LinkedIn: <a href=\"{html.escape(linkedin)}\"",
        f"<strong>LinkedIn:</strong> <a href=\"{html.escape(linkedin)}\"",
    )
    escaped = escaped.replace(
        f"GitHub: <a href=\"{html.escape(github)}\"",
        f"<strong>GitHub:</strong> <a href=\"{html.escape(github)}\"",
    )
    escaped = escaped.replace(
        f"LeetCode: <a href=\"{html.escape(leetcode)}\"",
        f"<strong>LeetCode:</strong> <a href=\"{html.escape(leetcode)}\"",
    )
    if phone:
        tel_href = re.sub(r"[^0-9+]", "", phone)
        escaped = escaped.replace(
            f"Contact: {html.escape(phone)}",
            f'<strong>Contact:</strong> <a href="tel:{tel_href}" style="color:#4f46e5;text-decoration:none;">{html.escape(phone)}</a>',
        )

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", escaped) if p.strip()]
    html_paragraphs = [
        f'<p style="margin:0 0 14px 0;line-height:1.65;color:#1e293b;font-size:15px;">{p.replace(chr(10), "<br />")}</p>'
        for p in paragraphs
    ]

    return (
        '<!DOCTYPE html>'
        '<html><body style="margin:0;padding:0;background-color:#f8fafc;font-family:Inter,-apple-system,Segoe UI,Roboto,Arial,sans-serif;">'
        '<div style="max-width:640px;margin:24px auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:28px 32px;">'
        + "".join(html_paragraphs)
        + "</div></body></html>"
    )


def ensure_signature_in_body(body_text: str, user: Any) -> str:
    """Append the mandatory signature with clickable links and contact number if missing."""
    text = (body_text or "").strip()
    linkedin = _uget(user, "linkedin_url", DEFAULT_LINKEDIN)
    github = _uget(user, "github_url", DEFAULT_GITHUB)
    leetcode = _uget(user, "leetcode_url", DEFAULT_LEETCODE)
    phone = _uget(user, "phone", DEFAULT_PHONE)

    if "best regards" not in text.lower() and "sincerely" not in text.lower():
        return f"{text}\n\n{build_signature_text(user)}"

    additions = []
    if linkedin and linkedin not in text:
        additions.append(f"LinkedIn: {linkedin}")
    if github and github not in text:
        additions.append(f"GitHub: {github}")
    if leetcode and leetcode not in text:
        additions.append(f"LeetCode: {leetcode}")
    if phone and phone not in text:
        additions.append(f"Contact: {phone}")
    if additions:
        text = text.rstrip() + "\n" + "\n".join(additions)
    return text


def run_email_quality_checks(
    subject: str,
    body_text: str,
    company_name: str | None,
    job_title: str | None,
    recipient_email: str | None,
    user: Any,
    has_resume_attachment: bool,
) -> dict[str, Any]:
    """Verify every mandatory quality check required before showing a draft."""
    lower = (body_text or "").lower()
    # Count words excluding signature block
    body_only = re.split(r"\n\s*(?:best regards|sincerely|warm regards),?", body_text or "", flags=re.IGNORECASE)[0]
    word_count = len(body_only.split())

    linkedin = _uget(user, "linkedin_url", DEFAULT_LINKEDIN)
    github = _uget(user, "github_url", DEFAULT_GITHUB)
    leetcode = _uget(user, "leetcode_url", DEFAULT_LEETCODE)
    phone = _uget(user, "phone", DEFAULT_PHONE)

    checks = {
        "has_company_name": bool(company_name and company_name.lower() in lower) if company_name else False,
        "has_job_title": bool(job_title and job_title.lower() in lower) if job_title else False,
        "has_recipient_email": bool(recipient_email and "@" in recipient_email),
        "has_education": ("mca" in lower or "bca" in lower),
        "mentions_attachment": ("attach" in lower or "resume" in lower),
        "has_resume_attachment": has_resume_attachment,
        "has_subject": bool(subject and len(subject.strip()) >= 8),
        "has_linkedin": bool(linkedin and linkedin in (body_text or "")),
        "has_github": bool(github and github in (body_text or "")),
        "has_leetcode": bool(leetcode and leetcode in (body_text or "")),
        "has_contact_number": bool(phone and phone in (body_text or "")),
        "has_signature": "best regards" in lower or "sincerely" in lower,
        "concise_word_count": 90 <= word_count <= 220,
    }
    passed = all([
        checks["has_subject"],
        checks["has_education"],
        checks["mentions_attachment"],
        checks["has_linkedin"],
        checks["has_github"],
        checks["has_leetcode"],
        checks["has_contact_number"],
        checks["has_signature"],
    ])
    issues = [k for k, v in checks.items() if not v]
    return {
        "passed": passed,
        "score": round(sum(1 for v in checks.values() if v) / len(checks) * 100),
        "word_count": word_count,
        "checks": checks,
        "issues": issues,
    }
