import logging
from datetime import timedelta
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db, next_id, strip_mongo_id, utcnow
from app.core.security import create_oauth_state, decrypt_secret, encrypt_secret, verify_oauth_state
from app.models.models import GMAIL_ACCOUNTS, new_gmail_account_doc
from app.schemas.schemas import GmailAccountResponse
from app.services.gmail_service import (
    GMAIL_SCOPES,
    exchange_code_for_tokens,
    generate_authorization_url,
    revoke_gmail_token,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/gmail", tags=["Gmail OAuth"])


def _list_accounts(db: Database, user_id: int) -> list[dict[str, Any]]:
    docs = db[GMAIL_ACCOUNTS].find({"user_id": user_id}).sort(
        [("is_default", DESCENDING), ("created_at", ASCENDING)]
    )
    return [strip_mongo_id(d) for d in docs]


@router.get("/status")
def gmail_status(user: dict[str, Any] = Depends(get_current_user), db: Database = Depends(get_db)):
    accounts = _list_accounts(db, user["id"])
    return {
        "oauth_configured": settings.gmail_configured,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "requested_scopes": GMAIL_SCOPES,
        "accounts": [GmailAccountResponse.model_validate(a) for a in accounts],
    }


@router.get("/accounts", response_model=list[GmailAccountResponse])
def list_gmail_accounts(user: dict[str, Any] = Depends(get_current_user), db: Database = Depends(get_db)):
    return _list_accounts(db, user["id"])


@router.get("/oauth/url")
def get_oauth_url(
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    if not settings.gmail_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Google OAuth credentials are missing. Configure GOOGLE_CLIENT_ID and "
                "GOOGLE_CLIENT_SECRET in your .env file (see docs/GOOGLE_CLOUD_SETUP.md)."
            ),
        )
    state = create_oauth_state(user["id"])
    url, code_verifier = generate_authorization_url(state=state)
    now = utcnow()
    # Store encrypted PKCE code_verifier for single-use verification in callback (10-min window)
    db.oauth_states.delete_many({"expires_at": {"$lt": now}})
    db.oauth_states.insert_one({
        "state": state,
        "user_id": user["id"],
        "encrypted_code_verifier": encrypt_secret(code_verifier) if code_verifier else "",
        "created_at": now,
        "expires_at": now + timedelta(minutes=10),
    })
    return {"authorization_url": url}


@router.get("/oauth/callback")
def oauth_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Database = Depends(get_db),
):
    frontend_redirect = f"{settings.FRONTEND_URL.rstrip('/')}/gmail"
    if error:
        return RedirectResponse(url=f"{frontend_redirect}?error={quote(error)}")
    if not code or not state:
        return RedirectResponse(url=f"{frontend_redirect}?error={quote('Missing OAuth code or state parameter')}")

    user_id = verify_oauth_state(state)
    if not user_id:
        return RedirectResponse(url=f"{frontend_redirect}?error={quote('Invalid or expired OAuth state token')}")

    state_doc = db.oauth_states.find_one_and_delete({"state": state, "user_id": user_id})
    code_verifier = None
    if state_doc and state_doc.get("encrypted_code_verifier"):
        code_verifier = decrypt_secret(state_doc["encrypted_code_verifier"])

    try:
        tokens = exchange_code_for_tokens(code, code_verifier=code_verifier)
    except Exception as exc:
        logger.exception("Gmail OAuth token exchange failed")
        return RedirectResponse(url=f"{frontend_redirect}?error={quote(str(exc)[:180])}")

    email_addr = tokens["email_address"].lower()
    if not email_addr:
        return RedirectResponse(url=f"{frontend_redirect}?error={quote('Google did not return an email address')}")

    existing = db[GMAIL_ACCOUNTS].find_one({"user_id": user_id, "email_address": email_addr})
    now = utcnow()
    if existing:
        updates: dict[str, Any] = {
            "display_name": tokens.get("display_name") or existing.get("display_name"),
            "scopes": tokens.get("scopes") or GMAIL_SCOPES,
            "connection_status": "connected",
            "last_verified_at": now,
        }
        if tokens["refresh_token"]:
            updates["encrypted_refresh_token"] = encrypt_secret(tokens["refresh_token"])
        db[GMAIL_ACCOUNTS].update_one({"id": existing["id"]}, {"$set": updates})
    else:
        if not tokens["refresh_token"]:
            return RedirectResponse(
                url=f"{frontend_redirect}?error={quote('No refresh token received. Remove app access in Google Account settings and reconnect.')}"
            )
        has_any = db[GMAIL_ACCOUNTS].count_documents({"user_id": user_id}) > 0
        doc = new_gmail_account_doc(
            account_id=next_id(db, GMAIL_ACCOUNTS),
            user_id=user_id,
            email_address=email_addr,
            display_name=tokens.get("display_name"),
            encrypted_refresh_token=encrypt_secret(tokens["refresh_token"]),
            scopes=tokens.get("scopes") or GMAIL_SCOPES,
            is_default=not has_any,
            last_verified_at=now,
        )
        db[GMAIL_ACCOUNTS].insert_one(doc)

    return RedirectResponse(url=f"{frontend_redirect}?connected={quote(email_addr)}")


@router.post("/accounts/{account_id}/default", response_model=GmailAccountResponse)
def set_default_account(
    account_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    account = db[GMAIL_ACCOUNTS].find_one({"id": account_id, "user_id": user["id"]})
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gmail account not found.")

    db[GMAIL_ACCOUNTS].update_many({"user_id": user["id"]}, {"$set": {"is_default": False}})
    db[GMAIL_ACCOUNTS].update_one({"id": account_id}, {"$set": {"is_default": True}})
    updated = db[GMAIL_ACCOUNTS].find_one({"id": account_id})
    return strip_mongo_id(updated)


@router.delete("/accounts/{account_id}")
def disconnect_gmail_account(
    account_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    account = db[GMAIL_ACCOUNTS].find_one({"id": account_id, "user_id": user["id"]})
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gmail account not found.")

    was_default = bool(account.get("is_default"))
    revoke_gmail_token(account.get("encrypted_refresh_token", ""))
    email = account["email_address"]
    db[GMAIL_ACCOUNTS].delete_one({"id": account_id})

    if was_default:
        nxt = db[GMAIL_ACCOUNTS].find_one({"user_id": user["id"]}, sort=[("created_at", ASCENDING)])
        if nxt:
            db[GMAIL_ACCOUNTS].update_one({"id": nxt["id"]}, {"$set": {"is_default": True}})

    return {"disconnected": True, "email_address": email}
