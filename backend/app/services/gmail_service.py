import base64
import logging
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, Optional

from app.core.config import settings
from app.core.security import decrypt_secret

logger = logging.getLogger(__name__)

# Minimum scopes necessary: send emails + identify the connected Gmail email address.
GMAIL_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/gmail.send",
]

TOKEN_URI = "https://oauth2.googleapis.com/token"
AUTH_URI = "https://accounts.google.com/o/oauth2/auth"


def _build_client_config() -> dict[str, Any]:
    if not settings.gmail_configured:
        raise RuntimeError(
            "Google OAuth credentials are not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env."
        )
    return {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID.strip(),
            "client_secret": settings.GOOGLE_CLIENT_SECRET.strip(),
            "auth_uri": AUTH_URI,
            "token_uri": TOKEN_URI,
            "redirect_uris": [settings.GOOGLE_REDIRECT_URI.strip()],
        }
    }


def generate_authorization_url(state: str) -> tuple[str, str]:
    """Generate Google OAuth 2.0 URL with PKCE and return (auth_url, code_verifier)."""
    from google_auth_oauthlib.flow import Flow

    flow = Flow.from_client_config(_build_client_config(), scopes=GMAIL_SCOPES)
    flow.redirect_uri = settings.GOOGLE_REDIRECT_URI.strip()
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent select_account",
        state=state,
    )
    return auth_url, (flow.code_verifier or "")


def exchange_code_for_tokens(code: str, code_verifier: Optional[str] = None) -> dict[str, Any]:
    from google_auth_oauthlib.flow import Flow
    from googleapiclient.discovery import build

    flow = Flow.from_client_config(_build_client_config(), scopes=GMAIL_SCOPES)
    flow.redirect_uri = settings.GOOGLE_REDIRECT_URI.strip()
    if code_verifier:
        flow.code_verifier = code_verifier
    flow.fetch_token(code=code)
    credentials = flow.credentials

    if not credentials.refresh_token:
        logger.warning("Google OAuth did not return a refresh_token (user may need to revoke prior consent).")

    oauth2 = build("oauth2", "v2", credentials=credentials, cache_discovery=False)
    user_info = oauth2.userinfo().get().execute()

    return {
        "email_address": user_info.get("email", "").lower(),
        "display_name": user_info.get("name", ""),
        "refresh_token": credentials.refresh_token or "",
        "scopes": list(credentials.scopes or GMAIL_SCOPES),
    }


def build_mime_message(
    sender_email: str,
    sender_name: str,
    recipient_email: str,
    subject: str,
    body_text: str,
    body_html: str,
    attachment_path: Optional[str] = None,
    attachment_filename: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
) -> dict[str, str]:
    """Build a RFC-compliant multipart MIME email with plain text, HTML, and optional PDF attachment."""
    msg = MIMEMultipart("mixed")
    msg["From"] = f"{sender_name} <{sender_email}>" if sender_name else sender_email
    msg["To"] = recipient_email
    msg["Subject"] = subject

    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(body_text, "plain", "utf-8"))
    alt.attach(MIMEText(body_html, "html", "utf-8"))
    msg.attach(alt)

    pdf_bytes: Optional[bytes] = attachment_bytes
    fname = attachment_filename or "resume.pdf"
    if pdf_bytes is None and attachment_path:
        path = Path(attachment_path)
        if not path.exists():
            raise FileNotFoundError(f"Selected resume PDF not found on disk: {attachment_filename or path.name}")
        pdf_bytes = path.read_bytes()
        fname = attachment_filename or path.name

    if pdf_bytes:
        part = MIMEBase("application", "pdf")
        part.set_payload(pdf_bytes)
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", "attachment", filename=fname)
        msg.attach(part)

    raw_bytes = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    return {"raw": raw_bytes}


def send_gmail_message(
    encrypted_refresh_token: str,
    sender_email: str,
    sender_name: str,
    recipient_email: str,
    subject: str,
    body_text: str,
    body_html: str,
    attachment_path: Optional[str] = None,
    attachment_filename: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
) -> dict[str, Any]:
    """Send an actual email via the official Gmail API using OAuth 2.0 refresh token."""
    if not settings.gmail_configured:
        raise RuntimeError(
            "Gmail API is not configured. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env and reconnect Gmail."
        )

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    refresh_token = decrypt_secret(encrypted_refresh_token)
    if not refresh_token:
        raise RuntimeError("Missing Gmail refresh token. Please disconnect and reconnect your Gmail account.")

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=settings.GOOGLE_CLIENT_ID.strip(),
        client_secret=settings.GOOGLE_CLIENT_SECRET.strip(),
        scopes=["https://www.googleapis.com/auth/gmail.send"],
    )
    creds.refresh(Request())

    service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    mime_body = build_mime_message(
        sender_email=sender_email,
        sender_name=sender_name,
        recipient_email=recipient_email,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
        attachment_path=attachment_path,
        attachment_filename=attachment_filename,
        attachment_bytes=attachment_bytes,
    )
    result = service.users().messages().send(userId="me", body=mime_body).execute()
    return {
        "gmail_message_id": result.get("id"),
        "gmail_thread_id": result.get("threadId"),
        "label_ids": result.get("labelIds", []),
    }


def revoke_gmail_token(encrypted_refresh_token: str) -> None:
    """Best-effort revoke OAuth refresh token with Google when disconnecting."""
    try:
        import httpx

        refresh_token = decrypt_secret(encrypted_refresh_token)
        if refresh_token:
            httpx.post(
                "https://oauth2.googleapis.com/revoke",
                params={"token": refresh_token},
                headers={"content-type": "application/x-www-form-urlencoded"},
                timeout=8,
            )
    except Exception as exc:
        logger.info("Best-effort token revocation skipped/failed: %s", exc)
