from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database

from app.api.deps import ensure_default_user, get_current_user
from app.core.database import get_db, strip_mongo_id
from app.core.security import create_access_token, verify_password
from app.models.models import USERS
from app.schemas.schemas import LoginRequest, ProfileResponse

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login")
def login(payload: LoginRequest, db: Database = Depends(get_db)):
    user = db[USERS].find_one({"email": payload.email.lower()})
    if not user or not user.get("password_hash") or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    clean = strip_mongo_id(user)
    token = create_access_token(clean["id"], clean["email"])
    return {"access_token": token, "token_type": "bearer", "user": ProfileResponse.model_validate(clean)}


@router.get("/me", response_model=ProfileResponse)
def me(user: dict[str, Any] = Depends(get_current_user)):
    return user


@router.post("/session")
def bootstrap_local_session(db: Database = Depends(get_db)):
    user = ensure_default_user(db)
    return {"user": ProfileResponse.model_validate(user)}
