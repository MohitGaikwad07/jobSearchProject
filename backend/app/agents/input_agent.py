import logging
import re
from datetime import datetime, timezone
from typing import Any

from app.agents.state import JobPilotState
from app.core.security import strip_prompt_injection_markers
from app.services.ocr_service import extract_text_from_screenshot
from app.services.scraper_service import EMAIL_REGEX, _is_junk_email, fetch_url_content

logger = logging.getLogger(__name__)


def _dedupe_paragraphs(chunks: list[str]) -> str:
    seen: set[str] = set()
    kept: list[str] = []
    for chunk in chunks:
        for raw_line in (chunk or "").splitlines():
            norm = re.sub(r"[ \t]+", " ", raw_line).strip()
            if len(norm) < 2:
                continue
            key = norm.lower()[:160]
            if key in seen:
                continue
            seen.add(key)
            # Filter obvious noisy boilerplate lines
            if re.match(r"^(cookie|accept all|privacy policy|terms of service|sign in|log in|share this job|report this job|similar jobs)\b", norm, re.IGNORECASE) and len(norm) < 90:
                continue
            kept.append(norm)
    return "\n".join(kept)


def input_processing_node(state: JobPilotState) -> dict[str, Any]:
    """Agent 1: Multimodal Input Processing Agent."""
    started = datetime.now(timezone.utc).isoformat()
    warnings = list(state.get("warnings") or [])
    trace = list(state.get("agent_trace") or [])

    collected_chunks: list[str] = []
    source_emails: set[str] = set()
    related_links: list[str] = []
    source_summary: dict[str, Any] = {
        "has_pasted_text": False,
        "screenshots_processed": [],
        "urls_processed": [],
    }

    # 1. Pasted Text
    raw_text = strip_prompt_injection_markers(state.get("raw_text") or "")
    if raw_text:
        collected_chunks.append(f"[SOURCE: PASTED TEXT]\n{raw_text}")
        source_summary["has_pasted_text"] = True
        for em in EMAIL_REGEX.findall(raw_text):
            low = em.lower()
            if not _is_junk_email(low):
                source_emails.add(low)

    # 2. Screenshots (Multimodal Vision -> OCR fallback)
    for shot in state.get("screenshots") or []:
        fname = shot.get("filename", "screenshot.png")
        ctype = shot.get("content_type", "image/png")
        data = shot.get("bytes", b"")
        res = extract_text_from_screenshot(image_bytes=data, mime_type=ctype, filename=fname)
        source_summary["screenshots_processed"].append({
            "filename": fname,
            "method": res["method"],
            "status": res["status"],
            "chars_extracted": len(res.get("text") or ""),
            "error": res.get("error"),
        })
        if res["status"] == "success" and res.get("text"):
            cleaned = strip_prompt_injection_markers(res["text"])
            collected_chunks.append(f"[SOURCE: SCREENSHOT {fname}]\n{cleaned}")
            for em in EMAIL_REGEX.findall(cleaned):
                low = em.lower()
                if not _is_junk_email(low):
                    source_emails.add(low)
        elif res.get("error"):
            warnings.append(f"Screenshot '{fname}': {res['error']}")

    # 3. Job URLs (BeautifulSoup -> Playwright fallback)
    for raw_url in state.get("urls") or []:
        url = (raw_url or "").strip()
        if not url:
            continue
        res = fetch_url_content(url, use_playwright_fallback=True)
        source_summary["urls_processed"].append({
            "url": url,
            "method": res["method"],
            "status": res["status"],
            "chars_extracted": len(res.get("text") or ""),
            "error": res.get("error"),
        })
        if res["status"] == "success" and res.get("text"):
            cleaned = strip_prompt_injection_markers(res["text"])
            collected_chunks.append(f"[SOURCE: URL {url}]\nTitle: {res.get('title','')}\n{cleaned}")
            for em in res.get("emails", []):
                if not _is_junk_email(em):
                    source_emails.add(em.lower())
            for lnk in res.get("related_links", []):
                if lnk not in related_links:
                    related_links.append(lnk)
        elif res.get("error"):
            warnings.append(f"URL '{url}': {res['error']}")

    normalized = _dedupe_paragraphs(collected_chunks)[:18000]

    # Also capture any URLs embedded inside pasted/screenshot text
    embedded_urls = re.findall(r"https?://[^\s<>)\"']+", normalized)
    for u in embedded_urls:
        if u not in related_links:
            related_links.append(u)

    trace.append({
        "agent": "Multimodal Input Processing Agent",
        "status": "completed" if normalized else "warning",
        "started_at": started,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "summary": (
            f"Combined text ({len(normalized)} chars), "
            f"{len(source_summary['screenshots_processed'])} screenshot(s), "
            f"{len(source_summary['urls_processed'])} URL(s), "
            f"{len(source_emails)} email(s) spotted."
        ),
    })

    return {
        "normalized_text": normalized,
        "source_emails": sorted(source_emails),
        "related_links": related_links[:20],
        "source_summary": source_summary,
        "warnings": warnings,
        "agent_trace": trace,
    }
