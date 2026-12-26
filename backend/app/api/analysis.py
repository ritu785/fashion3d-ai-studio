from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.models.db_models import BackgroundJob, ImageAnalysis, Project, User
from app.schemas.api_schemas import AnalysisUpdateRequest, AnalyzeImageRequest
from app.services.fashion_analysis import run_fashion_image_analysis
from app.utils.file_validation import resolve_storage_path
from app.utils.security import get_current_user

router = APIRouter(prefix="/api", tags=["AI Fashion Analysis"])
_ANALYSIS_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="fashion3d-analysis")


def _execute_analysis_job(job_id: str, user_id: str, project_id: str, image_url: str, reference_urls: list):
    db = SessionLocal()
    try:
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        if not job:
            return
        job.status = "processing"
        job.current_stage = "Analyzing fashion design"
        job.progress_percent = 35
        db.commit()

        img_path = resolve_storage_path(image_url)
        ref_paths = [resolve_storage_path(u) for u in reference_urls if u]
        report = run_fashion_image_analysis(img_path, project_id=project_id, reference_paths=ref_paths)

        analysis = ImageAnalysis(
            project_id=project_id,
            garment_category=report["garment_category"],
            garment_name=report.get("garment_name"),
            fashion_style=report.get("fashion_style"),
            design_description=report.get("design_description"),
            attributes=report["attributes"],
            color_palette=report["color_palette"],
            fabric_estimates=report["fabric_estimates"],
            confidence_scores=report["confidence_scores"],
            observed_details=report["observed_details"],
            estimated_details=report["estimated_details"],
            limitations=report["limitations"],
            pose_data=report["pose_data"],
            segmentation_url=report.get("segmentation_url"),
        )
        db.add(analysis)
        project = db.query(Project).filter(Project.id == project_id, Project.user_id == user_id).first()
        if project:
            project.status = "analyzed"
        db.commit()
        db.refresh(analysis)

        job.status = "completed"
        job.current_stage = "Analysis complete"
        job.progress_percent = 100
        job.result_data = {"analysis_id": analysis.id, "project_id": project_id, "report": report}
        job.updated_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        db.rollback()
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            db.commit()
    finally:
        db.close()


def _serialize_analysis(a: ImageAnalysis, extra: dict | None = None) -> dict:
    payload = {
        "analysis_id": a.id,
        "project_id": a.project_id,
        "garment_category": a.garment_category,
        "garment_name": a.garment_name,
        "fashion_style": a.fashion_style,
        "design_description": a.design_description,
        "attributes": a.attributes or {},
        "color_palette": a.color_palette or [],
        "fabric_estimates": a.fabric_estimates or {},
        "confidence_scores": a.confidence_scores or {},
        "observed_details": a.observed_details or [],
        "estimated_details": a.estimated_details or [],
        "limitations": a.limitations or [],
        "pose_data": a.pose_data or {},
        "segmentation_url": a.segmentation_url,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }
    if extra:
        payload.update(extra)
    return payload


@router.post("/analyze-image")
def analyze_image(
    payload: AnalyzeImageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img_path = resolve_storage_path(payload.image_url)
    if not img_path.exists():
        raise HTTPException(status_code=404, detail="Uploaded image not found.")

    if payload.project_id:
        project = db.query(Project).filter(
            Project.id == payload.project_id,
            Project.user_id == current_user.id,
        ).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found.")
    else:
        project = Project(
            user_id=current_user.id,
            project_name=payload.project_name or "Fashion Design Project",
            original_image_url=payload.image_url,
            reference_image_urls=payload.reference_image_urls,
            status="analyzing",
        )
        db.add(project)
        db.commit()
        db.refresh(project)

    job = BackgroundJob(
        user_id=current_user.id,
        project_id=project.id,
        job_type="analysis",
        status="queued" if payload.run_async else "processing",
        current_stage="Analyzing fashion design",
        stage_index=3,
        total_stages=5,
        progress_percent=20,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    if payload.run_async:
        _ANALYSIS_EXECUTOR.submit(
            _execute_analysis_job,
            job.id,
            current_user.id,
            project.id,
            payload.image_url,
            payload.reference_image_urls,
        )
        return {"job_id": job.id, "project_id": project.id, "status": "queued"}

    # Fast synchronous execution (<1s on CPU) while still creating a trackable job_id
    ref_paths = [resolve_storage_path(u) for u in payload.reference_image_urls if u]
    report = run_fashion_image_analysis(img_path, project_id=project.id, reference_paths=ref_paths)

    analysis = ImageAnalysis(
        project_id=project.id,
        garment_category=report["garment_category"],
        garment_name=report.get("garment_name"),
        fashion_style=report.get("fashion_style"),
        design_description=report.get("design_description"),
        attributes=report["attributes"],
        color_palette=report["color_palette"],
        fabric_estimates=report["fabric_estimates"],
        confidence_scores=report["confidence_scores"],
        observed_details=report["observed_details"],
        estimated_details=report["estimated_details"],
        limitations=report["limitations"],
        pose_data=report["pose_data"],
        segmentation_url=report.get("segmentation_url"),
    )
    db.add(analysis)
    project.status = "analyzed"
    db.commit()
    db.refresh(analysis)

    serialized = _serialize_analysis(
        analysis,
        extra={
            "image_quality": report.get("image_quality"),
            "color_summary": report.get("color_summary"),
            "recommended_references": report.get("recommended_references", []),
            "garment_mask_url": report.get("garment_mask_url"),
            "segmentation_engine": report.get("segmentation_engine"),
            "is_sketch": report.get("is_sketch", False),
        },
    )

    job.status = "completed"
    job.stage_index = 5
    job.current_stage = "Analysis complete"
    job.progress_percent = 100
    job.result_data = {"analysis_id": analysis.id, "project_id": project.id, "report": serialized}
    db.commit()

    return {"job_id": job.id, "project_id": project.id, "status": "completed", "analysis": serialized}


@router.get("/analysis/{job_id}")
def get_analysis_by_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(BackgroundJob).filter(
        BackgroundJob.id == job_id,
        BackgroundJob.user_id == current_user.id,
    ).first()
    if job:
        return {
            "job_id": job.id,
            "project_id": job.project_id,
            "status": job.status,
            "current_stage": job.current_stage,
            "progress_percent": job.progress_percent,
            "error_message": job.error_message,
            "analysis": (job.result_data or {}).get("report"),
        }

    # Also allow lookup directly by analysis_id if passed
    analysis = (
        db.query(ImageAnalysis)
        .join(Project, Project.id == ImageAnalysis.project_id)
        .filter(ImageAnalysis.id == job_id, Project.user_id == current_user.id)
        .first()
    )
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis job or report not found.")
    return {"job_id": job_id, "project_id": analysis.project_id, "status": "completed", "analysis": _serialize_analysis(analysis)}


@router.patch("/analysis/report/{analysis_id}")
def update_analysis_attributes(
    analysis_id: str,
    payload: AnalysisUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Allow the user to edit AI-detected attributes before generating the 3D model."""
    analysis = (
        db.query(ImageAnalysis)
        .join(Project, Project.id == ImageAnalysis.project_id)
        .filter(ImageAnalysis.id == analysis_id, Project.user_id == current_user.id)
        .first()
    )
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis report not found.")

    if payload.garment_category is not None:
        analysis.garment_category = payload.garment_category
    if payload.garment_name is not None:
        analysis.garment_name = payload.garment_name
    if payload.fashion_style is not None:
        analysis.fashion_style = payload.fashion_style
    if payload.design_description is not None:
        analysis.design_description = payload.design_description
    if payload.attributes is not None:
        merged = dict(analysis.attributes or {})
        merged.update(payload.attributes)
        analysis.attributes = merged
    if payload.fabric_estimates is not None:
        merged_f = dict(analysis.fabric_estimates or {})
        merged_f.update(payload.fabric_estimates)
        analysis.fabric_estimates = merged_f
    if payload.color_palette is not None:
        analysis.color_palette = payload.color_palette

    db.commit()
    db.refresh(analysis)
    return {"status": "updated", "analysis": _serialize_analysis(analysis)}
