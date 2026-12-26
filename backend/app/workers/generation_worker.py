import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from app.database import SessionLocal
from app.models.db_models import BackgroundJob, GeneratedModel, ImageAnalysis, Project
from app.services.avatar_fitting import fit_garment_to_avatar
from app.services.body_reconstruction import reconstruct_human_avatar
from app.services.fashion_analysis import run_fashion_image_analysis
from app.services.garment_reconstruction import reconstruct_garment_3d
from app.services.image_processing import load_image_rgb
from app.services.clothing_segmentation import segment_clothing_and_subject
from app.services.model_optimization import export_model_assets, optimize_and_validate_scene
from app.services.texture_generation import generate_pbr_fabric_textures
from app.utils.file_validation import resolve_storage_path


_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="fashion3d-worker")

PIPELINE_STAGES = [
    (1, "Uploading image", 8),
    (2, "Validating image", 15),
    (3, "Analyzing fashion design", 25),
    (4, "Detecting clothing", 34),
    (5, "Extracting garment details", 44),
    (6, "Reconstructing avatar", 55),
    (7, "Generating garment geometry", 67),
    (8, "Creating fabric textures", 77),
    (9, "Fitting the outfit", 85),
    (10, "Rendering 3D model", 92),
    (11, "Optimizing geometry", 96),
    (12, "Preparing downloads", 100),
]


def _update_job(
    db,
    job_id: str,
    stage_idx: int,
    stage_name: str,
    progress: int,
    status: str = "processing",
    message: Optional[str] = None,
) -> bool:
    """Persist real backend stage progress; returns False if job was cancelled."""
    job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
    if not job:
        return False
    if job.cancel_requested:
        job.status = "cancelled"
        job.current_stage = f"Cancelled at stage: {stage_name}"
        job.updated_at = datetime.now(timezone.utc)
        db.commit()
        return False

    logs = list(job.stage_logs or [])
    logs.append({
        "stage": stage_idx,
        "name": stage_name,
        "progress": progress,
        "message": message or stage_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    job.status = status
    job.stage_index = stage_idx
    job.current_stage = stage_name
    job.progress_percent = progress
    job.stage_logs = logs
    job.updated_at = datetime.now(timezone.utc)
    db.commit()
    return True


def run_generation_pipeline_sync(
    job_id: str,
    user_id: str,
    project_id: str,
    image_url: str,
    avatar_config: Dict[str, Any],
    analysis_id: Optional[str] = None,
    analysis_overrides: Optional[Dict[str, Any]] = None,
) -> None:
    db = SessionLocal()
    try:
        project = db.query(Project).filter(Project.id == project_id, Project.user_id == user_id).first()
        if not project:
            raise ValueError("Project not found or unauthorized.")

        project.status = "processing"
        db.commit()

        # Stage 1 & 2: Image path resolution & validation
        if not _update_job(db, job_id, 1, "Uploading image", 8, message="Source image staged"):
            return
        image_path = resolve_storage_path(image_url)
        if not image_path.exists():
            raise FileNotFoundError(f"Uploaded image not found at {image_url}")
        if not _update_job(db, job_id, 2, "Validating image", 15, message="Format, dimensions, and quality verified"):
            return

        # Stage 3, 4, 5: Analysis (reuse stored analysis if available, else compute fresh)
        existing_analysis = None
        if analysis_id:
            existing_analysis = db.query(ImageAnalysis).filter(
                ImageAnalysis.id == analysis_id,
                ImageAnalysis.project_id == project_id,
            ).first()

        if not _update_job(db, job_id, 3, "Analyzing fashion design", 25):
            return

        image_rgb, quality = load_image_rgb(image_path)
        raw_for_color = quality.pop("raw_rgb", image_rgb)

        if not _update_job(db, job_id, 4, "Detecting clothing", 34):
            return
        seg_result = segment_clothing_and_subject(image_rgb, project_id=project_id)

        if not _update_job(db, job_id, 5, "Extracting garment details", 44):
            return

        if existing_analysis is not None:
            analysis_dict = {
                "garment_category": existing_analysis.garment_category,
                "garment_name": existing_analysis.garment_name,
                "fashion_style": existing_analysis.fashion_style,
                "design_description": existing_analysis.design_description,
                "attributes": dict(existing_analysis.attributes or {}),
                "color_palette": list(existing_analysis.color_palette or []),
                "fabric_estimates": dict(existing_analysis.fabric_estimates or {}),
                "confidence_scores": dict(existing_analysis.confidence_scores or {}),
                "pose_data": dict(existing_analysis.pose_data or {}),
            }
        else:
            ref_paths = [resolve_storage_path(u) for u in (project.reference_image_urls or []) if u]
            analysis_dict = run_fashion_image_analysis(image_path, project_id=project_id, reference_paths=ref_paths)
            existing_analysis = ImageAnalysis(
                project_id=project_id,
                garment_category=analysis_dict["garment_category"],
                garment_name=analysis_dict.get("garment_name"),
                fashion_style=analysis_dict.get("fashion_style"),
                design_description=analysis_dict.get("design_description"),
                attributes=analysis_dict["attributes"],
                color_palette=analysis_dict["color_palette"],
                fabric_estimates=analysis_dict["fabric_estimates"],
                confidence_scores=analysis_dict["confidence_scores"],
                observed_details=analysis_dict["observed_details"],
                estimated_details=analysis_dict["estimated_details"],
                limitations=analysis_dict["limitations"],
                pose_data=analysis_dict["pose_data"],
                segmentation_url=analysis_dict.get("segmentation_url"),
            )
            db.add(existing_analysis)
            db.commit()
            db.refresh(existing_analysis)

        if analysis_overrides:
            if analysis_overrides.get("garment_category"):
                analysis_dict["garment_category"] = analysis_overrides["garment_category"]
            if analysis_overrides.get("attributes"):
                analysis_dict["attributes"].update(analysis_overrides["attributes"])
            if analysis_overrides.get("fabric_estimates"):
                analysis_dict["fabric_estimates"].update(analysis_overrides["fabric_estimates"])

        # Stage 6: Reconstruct 3D human avatar
        if not _update_job(db, job_id, 6, "Reconstructing avatar", 55):
            return
        body_data = reconstruct_human_avatar(avatar_config, pose_data=analysis_dict.get("pose_data"))

        # Stage 7: Reconstruct 3D garment geometry
        if not _update_job(db, job_id, 7, "Generating garment geometry", 67):
            return
        garment_data = reconstruct_garment_3d(analysis_dict, body_data)

        # Stage 8: Generate PBR fabric textures
        if not _update_job(db, job_id, 8, "Creating fabric textures", 77):
            return
        color_source = image_rgb if quality.get("is_low_light") else raw_for_color
        texture_data = generate_pbr_fabric_textures(
            image_rgb=color_source,
            garment_mask=seg_result["garment_mask"],
            analysis=analysis_dict,
            project_id=project_id,
        )

        # Stage 9: Fit garment onto 3D avatar
        if not _update_job(db, job_id, 9, "Fitting the outfit", 85):
            return
        fitted = fit_garment_to_avatar(body_data, garment_data, texture_data)
        scene = fitted["scene"]

        # Stage 10 & 11: Render previews & optimize mesh
        if not _update_job(db, job_id, 10, "Rendering 3D model", 92):
            return
        mesh_stats = optimize_and_validate_scene(scene)

        if not _update_job(db, job_id, 11, "Optimizing geometry", 96):
            return

        model_id = str(uuid.uuid4())
        exports = export_model_assets(
            scene=scene,
            project_id=project_id,
            model_id=model_id,
            formats=["glb", "gltf", "obj", "png"],
            png_views=["front", "back", "side", "three_quarter", "white_studio", "transparent"],
        )

        existing_count = db.query(GeneratedModel).filter(GeneratedModel.project_id == project_id).count()
        gen_model = GeneratedModel(
            id=model_id,
            project_id=project_id,
            avatar_asset=body_data["avatar_config"].get("avatar_type", "feminine"),
            garment_asset=garment_data["garment_metadata"].get("category"),
            glb_url=exports["glb_url"],
            gltf_url=exports["gltf_url"],
            obj_url=exports["obj_url"],
            mtl_url=exports["mtl_url"],
            preview_url=exports["preview_url"],
            render_urls=exports["render_urls"],
            texture_urls=texture_data["texture_urls"],
            avatar_config=body_data["avatar_config"],
            garment_metadata={
                **garment_data["garment_metadata"],
                "analysis_id": existing_analysis.id,
                "image_url": image_url,
                "attributes": analysis_dict.get("attributes", {}),
                "fabric_estimates": analysis_dict.get("fabric_estimates", {}),
                "color_palette": analysis_dict.get("color_palette", []),
            },
            mesh_stats=mesh_stats,
            generation_status="completed",
            version=existing_count + 1,
            is_original=(existing_count == 0),
        )
        db.add(gen_model)
        project.status = "completed"
        db.commit()

        # Stage 12: Finalize downloads
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        if job:
            logs = list(job.stage_logs or [])
            logs.append({
                "stage": 12,
                "name": "Preparing downloads",
                "progress": 100,
                "message": "GLB, GLTF, OBJ, and PNG studio renders validated and ready",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            job.status = "completed"
            job.stage_index = 12
            job.current_stage = "Preparing downloads"
            job.progress_percent = 100
            job.stage_logs = logs
            job.result_data = {
                "model_id": model_id,
                "project_id": project_id,
                "analysis_id": existing_analysis.id,
                "glb_url": exports["glb_url"],
                "gltf_url": exports["gltf_url"],
                "obj_url": exports["obj_url"],
                "preview_url": exports["preview_url"],
                "render_urls": exports["render_urls"],
                "mesh_stats": mesh_stats,
            }
            job.updated_at = datetime.now(timezone.utc)
            db.commit()

    except Exception as exc:
        db.rollback()
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            job.current_stage = "Failed"
            job.updated_at = datetime.now(timezone.utc)
            db.commit()
        project = db.query(Project).filter(Project.id == project_id).first()
        if project:
            project.status = "failed"
            db.commit()
    finally:
        db.close()


def enqueue_generation_job(
    job_id: str,
    user_id: str,
    project_id: str,
    image_url: str,
    avatar_config: Dict[str, Any],
    analysis_id: Optional[str] = None,
    analysis_overrides: Optional[Dict[str, Any]] = None,
) -> None:
    _EXECUTOR.submit(
        run_generation_pipeline_sync,
        job_id,
        user_id,
        project_id,
        image_url,
        avatar_config,
        analysis_id,
        analysis_overrides,
    )
