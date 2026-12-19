import base64
import hashlib
import hmac
import ipaddress
import logging
import re
import secrets
import socket
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import jwt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_IMAGE_MIMES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
PDF_MAGIC = b"%PDF-"


def _get_fernet() -> Fernet:
    raw_key = settings.TOKEN_ENCRYPTION_KEY.strip()
    if raw_key:
        try:
            return Fernet(raw_key.encode("utf-8"))
        except Exception as exc:
            logger.warning("Invalid TOKEN_ENCRYPTION_KEY format; deriving from SECRET_KEY: %s", exc)
    derived = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest())
    return Fernet(derived)


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        logger.error("Failed to decrypt secret token: %s", exc)
        raise ValueError("Unable to decrypt stored credential. Verify TOKEN_ENCRYPTION_KEY.") from exc


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "file").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned[:120] or f"file_{secrets.token_hex(4)}"


def validate_pdf_upload(filename: str, content: bytes, max_mb: int) -> None:
    if not filename or not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files (.pdf) are allowed for resumes.",
        )
    max_bytes = max_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Resume file exceeds the {max_mb} MB limit.",
        )
    if len(content) < 64 or not content[:1024].lstrip().startswith(PDF_MAGIC):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid PDF document.",
        )


def validate_image_upload(filename: str, content_type: str, content: bytes, max_mb: int) -> None:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PNG, JPG, JPEG, and WEBP screenshots are supported.",
        )
    if content_type and content_type.lower() not in ALLOWED_IMAGE_MIMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image content type: {content_type}",
        )
    if len(content) > max_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Screenshot exceeds the {max_mb} MB limit.",
        )
    if len(content) < 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty or corrupted.",
        )


def is_safe_external_url(url: str) -> tuple[bool, str]:
    """Validate URL scheme and block private/loopback/link-local hosts (SSRF protection)."""
    try:
        parsed = urlparse(url.strip())
    except Exception:
        return False, "Malformed URL"

    if parsed.scheme not in {"http", "https"}:
        return False, "Only http:// and https:// URLs are permitted"

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        return False, "Missing hostname"
    if hostname in {"localhost", "0.0.0.0", "127.0.0.1", "::1"} or hostname.endswith(".local"):
        return False, "Local/internal hostnames are blocked for security"

    try:
        infos = socket.getaddrinfo(hostname, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
                return False, "Private or reserved IP addresses are blocked for security"
    except socket.gaierror:
        # DNS resolution failure will be handled gracefully during fetch
        return True, ""

    return True, ""


def create_oauth_state(user_id: int) -> str:
    """Create an HMAC-signed OAuth state token valid for 10 minutes."""
    nonce = secrets.token_urlsafe(16)
    ts = int(time.time())
    payload = f"{user_id}:{ts}:{nonce}"
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}:{sig}".encode("utf-8")).decode("utf-8")


def verify_oauth_state(state: str, max_age_seconds: int = 600) -> Optional[int]:
    try:
        if not state or not isinstance(state, str):
            return None
        decoded_bytes = base64.urlsafe_b64decode(state.encode("utf-8"))
        if base64.urlsafe_b64encode(decoded_bytes).decode("utf-8") != state:
            return None
        decoded = decoded_bytes.decode("utf-8")
        parts = decoded.split(":")
        if len(parts) != 4:
            return None
        user_id_str, ts_str, nonce, sig = parts
        payload = f"{user_id_str}:{ts_str}:{nonce}"
        expected = hmac.new(settings.SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        if int(time.time()) - int(ts_str) > max_age_seconds:
            return None
        return int(user_id_str)
    except Exception:
        return None


def create_access_token(user_id: int, email: str, expires_hours: int = 24) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=expires_hours)).timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"pbkdf2${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt, expected = stored_hash.split("$")
        if algo != "pbkdf2":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def strip_prompt_injection_markers(text: str) -> str:
    """Neutralize common delimiter/role spoofing sequences in untrusted external text."""
    if not text:
        return ""
    cleaned = text.replace("\x00", "")
    # Neutralize attempts to close our XML untrusted-data wrapper
    cleaned = re.sub(r"</?\s*untrusted_job_data\s*>", "[removed-tag]", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"</?\s*system\s*>", "[removed-tag]", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()
