from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import trimesh

from app.database import get_db
from app.models.db_models import GeneratedModel, Project, User
from app.schemas.api_schemas import ExportModelRequest
from app.services.model_optimization import export_model_assets
from app.utils.file_validation import resolve_storage_path
from app.utils.security import get_current_user

router = APIRouter(prefix="/api", tags=["Export"])


@router.post("/export-model")
def export_model(
    payload: ExportModelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Exports and validates GLB, GLTF, OBJ+MTL, and PNG studio views from the stored
    3D model. Only returns download URLs for files that actually generated and passed validation.
    """
    model = (
        db.query(GeneratedModel)
        .join(Project, Project.id == GeneratedModel.project_id)
        .filter(GeneratedModel.id == payload.model_id, Project.user_id == current_user.id)
        .first()
    )
    if not model:
        raise HTTPException(status_code=404, detail="Model not found.")

    if not model.glb_url:
        raise HTTPException(status_code=400, detail="Model geometry has not been generated yet.")

    glb_path = resolve_storage_path(model.glb_url)
    if not glb_path.exists():
        raise HTTPException(status_code=404, detail="Stored GLB mesh file missing.")

    scene = trimesh.load(str(glb_path), force="scene")
    exports = export_model_assets(
        scene=scene,
        project_id=model.project_id,
        model_id=model.id,
        formats=payload.formats,
        png_views=payload.png_views,
    )

    # Persist newly validated URLs
    if exports.get("glb_url"):
        model.glb_url = exports["glb_url"]
    if exports.get("gltf_url"):
        model.gltf_url = exports["gltf_url"]
    if exports.get("obj_url"):
        model.obj_url = exports["obj_url"]
    if exports.get("mtl_url"):
        model.mtl_url = exports["mtl_url"]
    if exports.get("preview_url"):
        model.preview_url = exports["preview_url"]
    if exports.get("render_urls"):
        merged_renders = dict(model.render_urls or {})
        merged_renders.update(exports["render_urls"])
        model.render_urls = merged_renders
    db.commit()

    return {
        "model_id": model.id,
        "glb_url": model.glb_url,
        "gltf_url": model.gltf_url,
        "obj_url": model.obj_url,
        "mtl_url": model.mtl_url,
        "preview_url": model.preview_url,
        "render_urls": model.render_urls or {},
        "validated": exports.get("validated", {}),
    }
