from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.db_models import Project, User
from app.utils.file_validation import validate_and_save_upload
from app.utils.security import get_current_user

router = APIRouter(prefix="/api", tags=["Upload"])


@router.post("/upload-image")
async def upload_image(
    file: UploadFile = File(...),
    reference_files: Optional[List[UploadFile]] = File(default=None),
    project_id: Optional[str] = Form(default=None),
    project_name: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload primary fashion image (JPG, JPEG, PNG, WEBP) + optional multi-angle
    reference images. Validates file signature, resolution, and size.
    """
    _, primary_meta = await validate_and_save_upload(file, subdir=current_user.id)

    ref_metas = []
    if reference_files:
        for rf in reference_files[:4]:
            if rf.filename:
                _, r_meta = await validate_and_save_upload(rf, subdir=current_user.id)
                ref_metas.append(r_meta)

    ref_urls = [r["storage_url"] for r in ref_metas]

    if project_id:
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == current_user.id,
        ).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found.")
        project.original_image_url = primary_meta["storage_url"]
        if ref_urls:
            project.reference_image_urls = list(project.reference_image_urls or []) + ref_urls
        project.status = "uploaded"
        db.commit()
        db.refresh(project)
    else:
        title = (project_name or "").strip() or f"Look - {primary_meta['filename'].rsplit('.', 1)[0]}"
        project = Project(
            user_id=current_user.id,
            project_name=title[:200],
            original_image_url=primary_meta["storage_url"],
            reference_image_urls=ref_urls,
            status="uploaded",
        )
        db.add(project)
        db.commit()
        db.refresh(project)

    return {
        "project_id": project.id,
        "project_name": project.project_name,
        "image_url": primary_meta["storage_url"],
        "reference_image_urls": project.reference_image_urls or [],
        "image_meta": primary_meta,
        "reference_metas": ref_metas,
    }
