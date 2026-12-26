from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import trimesh

from app.config import settings
from app.database import get_db
from app.models.db_models import BackgroundJob, GeneratedModel, ImageAnalysis, Project, User
from app.schemas.api_schemas import GenerateFashionModelRequest, ReconstructGarmentRequest
from app.services.body_reconstruction import reconstruct_human_avatar
from app.services.clothing_segmentation import segment_clothing_and_subject
from app.services.fashion_analysis import run_fashion_image_analysis
from app.services.garment_reconstruction import reconstruct_garment_3d
from app.services.image_processing import load_image_rgb
from app.services.model_optimization import optimize_and_validate_scene
from app.services.texture_generation import generate_pbr_fabric_textures
from app.utils.file_validation import resolve_storage_path
from app.utils.security import get_current_user
from app.workers.generation_worker import enqueue_generation_job

router = APIRouter(prefix="/api", tags=["3D Reconstruction"])


@router.post("/reconstruct-garment")
def reconstruct_garment_only(
    payload: ReconstructGarmentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reconstructs standalone 3D garment geometry + PBR textures from an uploaded image."""
    project = db.query(Project).filter(
        Project.id == payload.project_id,
        Project.user_id == current_user.id,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    img_path = resolve_storage_path(payload.image_url)
    if not img_path.exists():
        raise HTTPException(status_code=404, detail="Source image not found.")

    image_rgb, quality = load_image_rgb(img_path)
    raw_for_color = quality.pop("raw_rgb", image_rgb)
    seg = segment_clothing_and_subject(image_rgb, project_id=project.id)
    analysis = run_fashion_image_analysis(img_path, project_id=project.id)
    if payload.analysis_overrides:
        analysis["attributes"].update(payload.analysis_overrides)

    body_data = reconstruct_human_avatar({"avatar_type": "mannequin", "body_proportions": "average", "pose": "standing"})
    garment_data = reconstruct_garment_3d(analysis, body_data)
    tex_data = generate_pbr_fabric_textures(raw_for_color, seg["garment_mask"], analysis, project.id)

    scene = trimesh.Scene()
    for name, mesh in garment_data["sub_meshes"].items():
        scene.add_geometry(mesh, node_name=name, geom_name=name)

    stats = optimize_and_validate_scene(scene)
    out_dir = settings.models_dir / project.id
    out_dir.mkdir(parents=True, exist_ok=True)
    glb_path = out_dir / "garment_only.glb"
    glb_path.write_bytes(scene.export(file_type="glb"))

    return {
        "project_id": project.id,
        "glb_url": f"/storage/{glb_path.relative_to(settings.storage_path).as_posix()}",
        "garment_metadata": garment_data["garment_metadata"],
        "texture_urls": tex_data["texture_urls"],
        "mesh_stats": stats,
    }


@router.post("/generate-fashion-model")
def generate_fashion_model(
    payload: GenerateFashionModelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Triggers the 12-stage asynchronous 3D fashion model reconstruction pipeline:
    image validation -> segmentation -> analysis -> avatar -> garment geometry ->
    PBR textures -> fitting -> optimization -> GLB/GLTF/OBJ/PNG export.
    """
    project = db.query(Project).filter(
        Project.id == payload.project_id,
        Project.user_id == current_user.id,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    image_url = payload.image_url or project.original_image_url
    if not image_url:
        raise HTTPException(status_code=400, detail="Project has no uploaded fashion image.")

    img_path = resolve_storage_path(image_url)
    if not img_path.exists():
        raise HTTPException(status_code=404, detail="Uploaded image file could not be located.")

    job = BackgroundJob(
        user_id=current_user.id,
        project_id=project.id,
        job_type="generation",
        status="queued",
        current_stage="Uploading image",
        stage_index=0,
        total_stages=12,
        progress_percent=0,
        stage_logs=[],
        result_data={
            "image_url": image_url,
            "avatar_config": payload.avatar_config.model_dump(),
            "analysis_id": payload.analysis_id,
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    enqueue_generation_job(
        job_id=job.id,
        user_id=current_user.id,
        project_id=project.id,
        image_url=image_url,
        avatar_config=payload.avatar_config.model_dump(),
        analysis_id=payload.analysis_id,
        analysis_overrides=payload.analysis_overrides,
    )

    return {
        "job_id": job.id,
        "project_id": project.id,
        "status": "queued",
        "total_stages": 12,
    }


@router.get("/generation-status/{job_id}")
def get_generation_status(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(BackgroundJob).filter(
        BackgroundJob.id == job_id,
        BackgroundJob.user_id == current_user.id,
    ).first()
    if not job:
        raise HTTPException(status_code=404, detail="Generation job not found.")

    return {
        "job_id": job.id,
        "project_id": job.project_id,
        "job_type": job.job_type,
        "status": job.status,
        "current_stage": job.current_stage,
        "stage_index": job.stage_index,
        "total_stages": job.total_stages,
        "progress_percent": job.progress_percent,
        "stage_logs": job.stage_logs or [],
        "result_data": job.result_data or {},
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
    }


@router.post("/generation-status/{job_id}/cancel")
def cancel_generation_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(BackgroundJob).filter(
        BackgroundJob.id == job_id,
        BackgroundJob.user_id == current_user.id,
    ).first()
    if not job:
        raise HTTPException(status_code=404, detail="Generation job not found.")
    if job.status in ("completed", "failed", "cancelled"):
        return {"job_id": job.id, "status": job.status}
    job.cancel_requested = True
    job.status = "cancelled"
    job.current_stage = "Cancellation requested"
    job.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"job_id": job.id, "status": "cancelled"}


@router.post("/generation-status/{job_id}/retry")
def retry_generation_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    old_job = db.query(BackgroundJob).filter(
        BackgroundJob.id == job_id,
        BackgroundJob.user_id == current_user.id,
    ).first()
    if not old_job:
        raise HTTPException(status_code=404, detail="Job not found.")

    meta = old_job.result_data or {}
    project = db.query(Project).filter(Project.id == old_job.project_id).first()
    image_url = meta.get("image_url") or (project.original_image_url if project else None)
    if not image_url or not project:
        raise HTTPException(status_code=400, detail="Cannot retry: source image or project missing.")

    new_job = BackgroundJob(
        user_id=current_user.id,
        project_id=project.id,
        job_type="generation",
        status="queued",
        current_stage="Uploading image",
        stage_index=0,
        total_stages=12,
        progress_percent=0,
        stage_logs=[],
        result_data=meta,
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    enqueue_generation_job(
        job_id=new_job.id,
        user_id=current_user.id,
        project_id=project.id,
        image_url=image_url,
        avatar_config=meta.get("avatar_config") or {"avatar_type": "feminine", "body_proportions": "average", "pose": "standing"},
        analysis_id=meta.get("analysis_id"),
    )
    return {"job_id": new_job.id, "status": "queued"}


@router.get("/model/{model_id}")
def get_generated_model(
    model_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = (
        db.query(GeneratedModel)
        .join(Project, Project.id == GeneratedModel.project_id)
        .filter(GeneratedModel.id == model_id, Project.user_id == current_user.id)
        .first()
    )
    if not model:
        raise HTTPException(status_code=404, detail="3D model not found.")

    versions = (
        db.query(GeneratedModel)
        .filter(GeneratedModel.project_id == model.project_id)
        .order_by(GeneratedModel.version.asc())
        .all()
    )

    return {
        "model_id": model.id,
        "project_id": model.project_id,
        "avatar_asset": model.avatar_asset,
        "garment_asset": model.garment_asset,
        "glb_url": model.glb_url,
        "gltf_url": model.gltf_url,
        "obj_url": model.obj_url,
        "mtl_url": model.mtl_url,
        "preview_url": model.preview_url,
        "render_urls": model.render_urls or {},
        "texture_urls": model.texture_urls or {},
        "avatar_config": model.avatar_config or {},
        "garment_metadata": model.garment_metadata or {},
        "mesh_stats": model.mesh_stats or {},
        "generation_status": model.generation_status,
        "version": model.version,
        "is_original": model.is_original,
        "created_at": model.created_at.isoformat() if model.created_at else None,
        "versions": [
            {
                "model_id": v.id,
                "version": v.version,
                "is_original": v.is_original,
                "glb_url": v.glb_url,
                "preview_url": v.preview_url,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ],
    }
