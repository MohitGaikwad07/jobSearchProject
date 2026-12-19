from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db, next_id, strip_mongo_id, utcnow
from app.core.security import validate_pdf_upload
from app.models.models import RESUMES, new_resume_doc
from app.schemas.schemas import ResumeResponse
from app.services.pdf_service import (
    delete_resume_file,
    delete_resume_from_gridfs,
    extract_text_from_pdf_bytes,
    parse_resume_metadata,
    read_resume_bytes,
    save_resume_file,
    save_resume_to_gridfs,
)

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])

RESUME_LABELS = {
    "ai": "AI / Machine Learning Resume",
    "software": "Software Developer Resume",
}


@router.get("", response_model=list[ResumeResponse])
def list_resumes(user: dict[str, Any] = Depends(get_current_user), db: Database = Depends(get_db)):
    docs = db[RESUMES].find({"user_id": user["id"]}).sort(
        [("resume_type", ASCENDING), ("uploaded_at", DESCENDING)]
    )
    return [strip_mongo_id(d) for d in docs]


@router.post("/upload", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    resume_type: str = Form(...),
    file: UploadFile = File(...),
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    rtype = resume_type.strip().lower()
    if rtype not in RESUME_LABELS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="resume_type must be either 'ai' or 'software'.",
        )

    content = await file.read()
    validate_pdf_upload(file.filename or "resume.pdf", content, settings.MAX_RESUME_SIZE_MB)

    try:
        extracted_text, page_count = extract_text_from_pdf_bytes(content)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse PDF document: {exc}",
        )

    metadata = parse_resume_metadata(extracted_text)
    stored_filename, dest_path, sha256_hash = save_resume_file(user["id"], rtype, file.filename or "resume.pdf", content)
    gridfs_file_id = save_resume_to_gridfs(
        db=db,
        filename=file.filename or "resume.pdf",
        content=content,
        metadata={"user_id": user["id"], "resume_type": rtype, "sha256": sha256_hash},
    )

    existing = db[RESUMES].find_one({"user_id": user["id"], "resume_type": rtype})
    if existing:
        delete_resume_file(existing.get("file_path", ""))
        delete_resume_from_gridfs(db, existing.get("gridfs_file_id"))
        updates = {
            "label": RESUME_LABELS[rtype],
            "filename": file.filename or "resume.pdf",
            "stored_filename": stored_filename,
            "file_path": str(dest_path),
            "gridfs_file_id": gridfs_file_id,
            "file_size_bytes": len(content),
            "page_count": page_count,
            "sha256_hash": sha256_hash,
            "extracted_text": extracted_text,
            "parsed_metadata": metadata,
            "uploaded_at": utcnow(),
        }
        db[RESUMES].update_one({"id": existing["id"]}, {"$set": updates})
        return strip_mongo_id(db[RESUMES].find_one({"id": existing["id"]}))

    doc = new_resume_doc(
        resume_id=next_id(db, RESUMES),
        user_id=user["id"],
        resume_type=rtype,
        label=RESUME_LABELS[rtype],
        filename=file.filename or "resume.pdf",
        stored_filename=stored_filename,
        file_path=str(dest_path),
        gridfs_file_id=gridfs_file_id,
        file_size_bytes=len(content),
        page_count=page_count,
        sha256_hash=sha256_hash,
        extracted_text=extracted_text,
        parsed_metadata=metadata,
    )
    db[RESUMES].insert_one(doc)
    return strip_mongo_id(doc)


@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(
    resume_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    resume = db[RESUMES].find_one({"id": resume_id, "user_id": user["id"]})
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    return strip_mongo_id(resume)


@router.get("/{resume_id}/download")
def download_resume(
    resume_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    resume = db[RESUMES].find_one({"id": resume_id, "user_id": user["id"]})
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    try:
        pdf_bytes = read_resume_bytes(db, resume)
    except FileNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume file missing from storage.")
    safe_fname = (resume.get("filename") or "resume.pdf").replace('"', "")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_fname}"'},
    )


@router.delete("/{resume_id}")
def delete_resume(
    resume_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    resume = db[RESUMES].find_one({"id": resume_id, "user_id": user["id"]})
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    delete_resume_file(resume.get("file_path", ""))
    delete_resume_from_gridfs(db, resume.get("gridfs_file_id"))
    db[RESUMES].delete_one({"id": resume_id})
    return {"deleted": True, "id": resume_id}
