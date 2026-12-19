from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.api.deps import get_current_user
from app.core.database import get_db, strip_mongo_id, utcnow
from app.models.models import USERS
from app.schemas.schemas import ProfileResponse, ProfileUpdate

router = APIRouter(prefix="/api/profile", tags=["Profile"])


@router.get("", response_model=ProfileResponse)
def get_profile(user: dict[str, Any] = Depends(get_current_user)):
    return user


@router.put("", response_model=ProfileResponse)
def update_profile(
    payload: ProfileUpdate,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    data = payload.model_dump(exclude_unset=True)
    if "email" in data and data["email"]:
        data["email"] = data["email"].lower()
    data["updated_at"] = utcnow()
    db[USERS].update_one({"id": user["id"]}, {"$set": data})
    updated = db[USERS].find_one({"id": user["id"]})
    return strip_mongo_id(updated)
