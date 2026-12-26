from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.db_models import BackgroundJob, GeneratedModel, ImageAnalysis, Project, User
from app.schemas.api_schemas import ProjectCreateRequest, ProjectUpdateRequest
from app.utils.security import get_current_user

router = APIRouter(prefix="/api", tags=["Projects"])


def _serialize_project(p: Project, db: Session) -> dict:
    latest_analysis = (
        db.query(ImageAnalysis)
        .filter(ImageAnalysis.project_id == p.id)
        .order_by(ImageAnalysis.created_at.desc())
        .first()
    )
    latest_model = (
        db.query(GeneratedModel)
        .filter(GeneratedModel.project_id == p.id)
        .order_by(GeneratedModel.version.desc())
        .first()
    )
    all_models = (
        db.query(GeneratedModel)
        .filter(GeneratedModel.project_id == p.id)
        .order_by(GeneratedModel.version.desc())
        .all()
    )
    return {
        "id": p.id,
        "project_name": p.project_name,
        "original_image_url": p.original_image_url,
        "reference_image_urls": p.reference_image_urls or [],
        "status": p.status,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        "latest_analysis": {
            "analysis_id": latest_analysis.id,
            "garment_category": latest_analysis.garment_category,
            "garment_name": latest_analysis.garment_name,
            "fashion_style": latest_analysis.fashion_style,
            "design_description": latest_analysis.design_description,
            "attributes": latest_analysis.attributes or {},
            "color_palette": latest_analysis.color_palette or [],
            "fabric_estimates": latest_analysis.fabric_estimates or {},
            "confidence_scores": latest_analysis.confidence_scores or {},
            "observed_details": latest_analysis.observed_details or [],
            "estimated_details": latest_analysis.estimated_details or [],
            "limitations": latest_analysis.limitations or [],
            "pose_data": latest_analysis.pose_data or {},
            "segmentation_url": latest_analysis.segmentation_url,
        } if latest_analysis else None,
        "latest_model": {
            "model_id": latest_model.id,
            "glb_url": latest_model.glb_url,
            "gltf_url": latest_model.gltf_url,
            "obj_url": latest_model.obj_url,
            "preview_url": latest_model.preview_url,
            "render_urls": latest_model.render_urls or {},
            "texture_urls": latest_model.texture_urls or {},
            "avatar_config": latest_model.avatar_config or {},
            "garment_metadata": latest_model.garment_metadata or {},
            "mesh_stats": latest_model.mesh_stats or {},
            "version": latest_model.version,
            "is_original": latest_model.is_original,
            "generation_status": latest_model.generation_status,
        } if latest_model else None,
        "model_count": len(all_models),
    }


@router.get("/projects")
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    projects = (
        db.query(Project)
        .filter(Project.user_id == current_user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    return {"projects": [_serialize_project(p, db) for p in projects]}


@router.post("/projects", status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = Project(
        user_id=current_user.id,
        project_name=payload.project_name.strip(),
        original_image_url=payload.original_image_url,
        reference_image_urls=payload.reference_image_urls,
        status="created",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _serialize_project(project, db)


@router.get("/projects/{project_id}")
def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return _serialize_project(project, db)


@router.patch("/projects/{project_id}")
def rename_project(
    project_id: str,
    payload: ProjectUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    project.project_name = payload.project_name.strip()
    db.commit()
    db.refresh(project)
    return _serialize_project(project, db)


@router.post("/projects/{project_id}/duplicate", status_code=status.HTTP_201_CREATED)
def duplicate_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    src = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()
    if not src:
        raise HTTPException(status_code=404, detail="Project not found.")

    dup = Project(
        user_id=current_user.id,
        project_name=f"{src.project_name} (Copy)",
        original_image_url=src.original_image_url,
        reference_image_urls=list(src.reference_image_urls or []),
        status=src.status,
    )
    db.add(dup)
    db.commit()
    db.refresh(dup)

    # Duplicate latest analysis & latest model metadata references
    for a in src.analyses:
        db.add(ImageAnalysis(
            project_id=dup.id,
            garment_category=a.garment_category,
            garment_name=a.garment_name,
            fashion_style=a.fashion_style,
            design_description=a.design_description,
            attributes=a.attributes,
            color_palette=a.color_palette,
            fabric_estimates=a.fabric_estimates,
            confidence_scores=a.confidence_scores,
            observed_details=a.observed_details,
            estimated_details=a.estimated_details,
            limitations=a.limitations,
            pose_data=a.pose_data,
            segmentation_url=a.segmentation_url,
        ))
    for m in src.models:
        db.add(GeneratedModel(
            project_id=dup.id,
            avatar_asset=m.avatar_asset,
            garment_asset=m.garment_asset,
            glb_url=m.glb_url,
            gltf_url=m.gltf_url,
            obj_url=m.obj_url,
            mtl_url=m.mtl_url,
            preview_url=m.preview_url,
            render_urls=m.render_urls,
            texture_urls=m.texture_urls,
            avatar_config=m.avatar_config,
            garment_metadata=m.garment_metadata,
            mesh_stats=m.mesh_stats,
            generation_status=m.generation_status,
            version=m.version,
            is_original=m.is_original,
        ))
    db.commit()
    return _serialize_project(dup, db)


@router.delete("/projects/{project_id}")
def delete_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    db.delete(project)
    db.commit()
    return {"deleted": True, "project_id": project_id}


@router.get("/jobs")
def list_generation_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.user_id == current_user.id)
        .order_by(BackgroundJob.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "jobs": [
            {
                "job_id": j.id,
                "project_id": j.project_id,
                "job_type": j.job_type,
                "status": j.status,
                "current_stage": j.current_stage,
                "stage_index": j.stage_index,
                "total_stages": j.total_stages,
                "progress_percent": j.progress_percent,
                "result_data": j.result_data or {},
                "error_message": j.error_message,
                "created_at": j.created_at.isoformat() if j.created_at else None,
            }
            for j in jobs
        ]
    }
