import logging
import re
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.core.security import is_safe_external_url

logger = logging.getLogger(__name__)

EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
NOISE_TAGS = {"script", "style", "noscript", "svg", "iframe", "header", "footer", "nav", "aside"}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

BLOCK_INDICATORS = [
    "verify you are human",
    "captcha",
    "cloudflare",
    "access denied",
    "sign in to view",
    "authwall",
    "just a moment...",
    "enable javascript and cookies",
]


def _parse_html(html: str, base_url: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "lxml")

    # Collect mailto links before decomposing header/footer/nav
    mailto_emails = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.lower().startswith("mailto:"):
            addr = href[7:].split("?")[0].strip()
            if EMAIL_REGEX.fullmatch(addr):
                mailto_emails.append(addr.lower())

    full_raw_text = soup.get_text(" ", strip=True)
    text_emails = [e.lower() for e in EMAIL_REGEX.findall(full_raw_text)]
    emails = sorted(set(mailto_emails + text_emails))

    # Extract career/contact links for downstream research
    related_links = []
    for a in soup.find_all("a", href=True):
        label = (a.get_text(" ", strip=True) or "").lower()
        href = a["href"].strip()
        if any(k in label or k in href.lower() for k in ("career", "job", "contact", "about", "hiring", "join")):
            abs_url = urljoin(base_url, href)
            if abs_url.startswith(("http://", "https://")) and abs_url not in related_links:
                related_links.append(abs_url)
        if len(related_links) >= 12:
            break

    title = soup.title.get_text(" ", strip=True) if soup.title else ""

    # Clean noise tags for readable job description text
    for tag in soup.find_all(NOISE_TAGS):
        tag.decompose()

    main = soup.find("main") or soup.find("article") or soup.body or soup
    text = main.get_text("\n", strip=True)
    lines = [ln.strip() for ln in text.splitlines() if len(ln.strip()) > 2]
    cleaned_text = "\n".join(lines)[:15000]

    return {
        "title": title,
        "text": cleaned_text,
        "emails": [e for e in emails if not _is_junk_email(e)],
        "related_links": related_links,
    }


def _is_junk_email(email: str) -> bool:
    bad_ext = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".css", ".js")
    if email.endswith(bad_ext):
        return True
    bad_domains = ("example.com", "sentry.io", "wixpress.com", "schema.org", "w3.org")
    return any(email.endswith("@" + d) or ("@" in email and email.split("@")[1] == d) for d in bad_domains)


def _looks_blocked(text: str, status_code: int) -> bool:
    if status_code in {401, 403, 429, 503}:
        return True
    lower = (text or "").lower()
    if len(lower) < 400 and any(ind in lower for ind in BLOCK_INDICATORS):
        return True
    if "authwall" in lower or "verify you are human" in lower:
        return True
    return False


def fetch_url_content(url: str, use_playwright_fallback: bool = True) -> dict[str, Any]:
    """
    Safely fetch a publicly accessible URL using BeautifulSoup (static) and optionally
    Playwright (dynamic JS). Never attempts to bypass logins, CAPTCHAs, or access controls.
    """
    url = (url or "").strip()
    safe, reason = is_safe_external_url(url)
    if not safe:
        return {
            "url": url,
            "status": "blocked",
            "method": "validation",
            "text": "",
            "title": "",
            "emails": [],
            "related_links": [],
            "error": reason,
        }

    # 1. Static HTTP fetch with BeautifulSoup
    try:
        with httpx.Client(timeout=settings.SCRAPE_TIMEOUT_SECONDS, follow_redirects=True, headers=HEADERS) as client:
            resp = client.get(url)
            final_safe, final_reason = is_safe_external_url(str(resp.url))
            if not final_safe:
                return {
                    "url": url,
                    "status": "blocked",
                    "method": "redirect-check",
                    "text": "",
                    "title": "",
                    "emails": [],
                    "related_links": [],
                    "error": f"Redirect target blocked: {final_reason}",
                }

            parsed = _parse_html(resp.text, str(resp.url))
            if _looks_blocked(resp.text, resp.status_code):
                return {
                    "url": url,
                    "status": "restricted",
                    "method": "httpx",
                    "text": "",
                    "title": parsed["title"],
                    "emails": [],
                    "related_links": [],
                    "error": (
                        f"This page appears to require login, returned HTTP {resp.status_code}, or has bot protection. "
                        "JobPilot AI does not bypass access controls — please paste the job text or upload screenshots."
                    ),
                }

            if len(parsed["text"]) >= 250 or not (use_playwright_fallback and settings.PLAYWRIGHT_ENABLED):
                return {
                    "url": url,
                    "status": "success" if parsed["text"] else "empty",
                    "method": "beautifulsoup",
                    "title": parsed["title"],
                    "text": parsed["text"],
                    "emails": parsed["emails"],
                    "related_links": parsed["related_links"],
                    "error": None if parsed["text"] else "Page loaded but contained very little readable text.",
                }
    except Exception as exc:
        logger.warning("Static fetch failed for %s: %s", url, exc)

    # 2. Optional Playwright fallback for JS-rendered public pages
    if use_playwright_fallback and settings.PLAYWRIGHT_ENABLED:
        pw_res = _fetch_with_playwright(url)
        if pw_res:
            return pw_res

    return {
        "url": url,
        "status": "failed",
        "method": "none",
        "text": "",
        "title": "",
        "emails": [],
        "related_links": [],
        "error": (
            "Could not extract content from this URL. Please paste the job description text "
            "or upload screenshots of the posting instead."
        ),
    }


def _fetch_with_playwright(url: str) -> dict[str, Any] | None:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(user_agent=HEADERS["User-Agent"])
                resp = page.goto(url, wait_until="domcontentloaded", timeout=settings.PLAYWRIGHT_TIMEOUT_MS)
                page.wait_for_timeout(1500)
                status_code = resp.status if resp else 200
                html = page.content()
                parsed = _parse_html(html, page.url)
                if _looks_blocked(html, status_code):
                    return {
                        "url": url,
                        "status": "restricted",
                        "method": "playwright",
                        "text": "",
                        "title": parsed["title"],
                        "emails": [],
                        "related_links": [],
                        "error": (
                            "This page requires login or bot verification. "
                            "Please paste the job description text or upload screenshots."
                        ),
                    }
                return {
                    "url": url,
                    "status": "success" if parsed["text"] else "empty",
                    "method": "playwright",
                    "title": parsed["title"],
                    "text": parsed["text"],
                    "emails": parsed["emails"],
                    "related_links": parsed["related_links"],
                    "error": None,
                }
            finally:
                browser.close()
    except Exception as exc:
        logger.info("Playwright fallback unavailable or failed for %s: %s", url, exc)
        return None


def extract_domain(url: str) -> str:
    if not url:
        return ""
    candidate = url if url.startswith(("http://", "https://")) else f"https://{url}"
    try:
        host = (urlparse(candidate).hostname or "").lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""
