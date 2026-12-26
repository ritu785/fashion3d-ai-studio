import uuid
from fastapi import APIRouter, Depends
import trimesh

from app.config import settings
from app.models.db_models import User
from app.schemas.api_schemas import GenerateAvatarRequest
from app.services.body_reconstruction import reconstruct_human_avatar
from app.services.model_optimization import optimize_and_validate_scene
from app.utils.security import get_current_user

router = APIRouter(prefix="/api", tags=["Avatar"])


@router.post("/generate-avatar")
def generate_avatar(
    payload: GenerateAvatarRequest,
    current_user: User = Depends(get_current_user),
):
    """Generates a standalone configurable 3D virtual human fashion avatar GLB."""
    body_data = reconstruct_human_avatar(payload.avatar_config.model_dump(), pose_data=payload.pose_data)

    scene = trimesh.Scene()
    scene.add_geometry(body_data["body_mesh"], node_name="AvatarBody", geom_name="AvatarBody")
    if body_data.get("hair_mesh") is not None:
        scene.add_geometry(body_data["hair_mesh"], node_name="AvatarHair", geom_name="AvatarHair")

    stats = optimize_and_validate_scene(scene)
    avatar_id = uuid.uuid4().hex[:12]
    out_dir = settings.models_dir / (payload.project_id or "avatars")
    out_dir.mkdir(parents=True, exist_ok=True)
    glb_path = out_dir / f"avatar_{avatar_id}.glb"
    glb_path.write_bytes(scene.export(file_type="glb"))

    return {
        "avatar_id": avatar_id,
        "glb_url": f"/storage/{glb_path.relative_to(settings.storage_path).as_posix()}",
        "avatar_config": body_data["avatar_config"],
        "mesh_stats": stats,
    }
