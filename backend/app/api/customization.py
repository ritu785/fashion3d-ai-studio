import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.db_models import Customization, GeneratedModel, ImageAnalysis, Project, User
from app.schemas.api_schemas import CustomizeModelRequest
from app.services.avatar_fitting import fit_garment_to_avatar
from app.services.body_reconstruction import reconstruct_human_avatar
from app.services.clothing_segmentation import segment_clothing_and_subject
from app.services.garment_reconstruction import reconstruct_garment_3d
from app.services.image_processing import load_image_rgb
from app.services.model_optimization import export_model_assets, optimize_and_validate_scene
from app.services.texture_generation import generate_pbr_fabric_textures
from app.utils.file_validation import resolve_storage_path
from app.utils.security import get_current_user

router = APIRouter(prefix="/api", tags=["Customization"])


@router.post("/customize-model")
def customize_model(
    payload: CustomizeModelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Applies targeted attribute or avatar customizations while preserving unrelated
    garment attributes and keeping the original generated version intact.
    """
    base_model = (
        db.query(GeneratedModel)
        .join(Project, Project.id == GeneratedModel.project_id)
        .filter(GeneratedModel.id == payload.model_id, Project.user_id == current_user.id)
        .first()
    )
    if not base_model:
        raise HTTPException(status_code=404, detail="Base model not found.")

    project = db.query(Project).filter(Project.id == base_model.project_id).first()
    meta = dict(base_model.garment_metadata or {})
    image_url = meta.get("image_url") or (project.original_image_url if project else None)
    if not image_url:
        raise HTTPException(status_code=400, detail="Original source image missing for model customization.")

    img_path = resolve_storage_path(image_url)
    image_rgb, quality = load_image_rgb(img_path)
    raw_for_color = quality.pop("raw_rgb", image_rgb)
    seg = segment_clothing_and_subject(image_rgb, project_id=base_model.project_id)

    # Load stored analysis context
    analysis_record = None
    if meta.get("analysis_id"):
        analysis_record = db.query(ImageAnalysis).filter(ImageAnalysis.id == meta["analysis_id"]).first()

    analysis_dict = {
        "garment_category": meta.get("category") or (analysis_record.garment_category if analysis_record else "Dress"),
        "attributes": dict(meta.get("attributes") or (analysis_record.attributes if analysis_record else {})),
        "fabric_estimates": dict(meta.get("fabric_estimates") or (analysis_record.fabric_estimates if analysis_record else {})),
        "color_palette": list(meta.get("color_palette") or (analysis_record.color_palette if analysis_record else [])),
        "pose_data": dict(analysis_record.pose_data if analysis_record else {}),
    }

    mods = dict(payload.modifications or {})
    # Separate avatar changes from garment changes so changing avatar does NOT redesign the outfit!
    avatar_config = dict(base_model.avatar_config or {"avatar_type": "feminine", "body_proportions": "average", "pose": "standing", "hairstyle": "sleek_bun"})
    for k in ("avatar_type", "body_proportions", "pose", "hairstyle", "skin_tone"):
        if k in mods and mods[k] is not None:
            avatar_config[k] = mods[k]

    garment_custom = {}
    field_map = {
        "fabric_color": "fabric_color",
        "fabric_material": "fabric_material",
        "sleeve_length": "sleeve_design",
        "sleeve_design": "sleeve_design",
        "neckline": "neckline",
        "dress_length": "garment_length",
        "garment_length": "garment_length",
        "waist_fitting": "fitting",
        "fitting": "fitting",
        "silhouette": "silhouette",
        "embroidery": "embroidery",
        "prints": "prints",
        "decorative_elements": "decorative_elements",
        "lace": "lace",
        "buttons": "buttons",
        "accessories": "accessories",
    }
    for src_k, dst_k in field_map.items():
        if src_k in mods and mods[src_k] is not None:
            garment_custom[dst_k] = mods[src_k]
            if dst_k in analysis_dict["attributes"]:
                analysis_dict["attributes"][dst_k] = mods[src_k]

    if "fabric_color" in mods and mods["fabric_color"]:
        garment_custom["fabric_color"] = mods["fabric_color"]
    if "fabric_material" in mods and mods["fabric_material"]:
        garment_custom["fabric_material"] = mods["fabric_material"]
        analysis_dict["fabric_estimates"]["primary_fabric"] = mods["fabric_material"]

    body_data = reconstruct_human_avatar(avatar_config, pose_data=analysis_dict.get("pose_data"))
    garment_data = reconstruct_garment_3d(analysis_dict, body_data, customization=garment_custom)
    color_source = image_rgb if quality.get("is_low_light") else raw_for_color
    texture_data = generate_pbr_fabric_textures(
        image_rgb=color_source,
        garment_mask=seg["garment_mask"],
        analysis=analysis_dict,
        project_id=base_model.project_id,
        customization=garment_custom,
    )

    fitted = fit_garment_to_avatar(body_data, garment_data, texture_data)
    scene = fitted["scene"]
    mesh_stats = optimize_and_validate_scene(scene)

    new_model_id = str(uuid.uuid4())
    exports = export_model_assets(
        scene=scene,
        project_id=base_model.project_id,
        model_id=new_model_id,
        formats=["glb", "gltf", "obj", "png"],
        png_views=["front", "back", "side", "three_quarter", "white_studio", "transparent"],
    )

    max_ver = (
        db.query(GeneratedModel)
        .filter(GeneratedModel.project_id == base_model.project_id)
        .count()
    )
    new_model = GeneratedModel(
        id=new_model_id,
        project_id=base_model.project_id,
        avatar_asset=avatar_config.get("avatar_type", "feminine"),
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
            **meta,
            **garment_data["garment_metadata"],
            "attributes": analysis_dict["attributes"],
            "fabric_estimates": analysis_dict["fabric_estimates"],
            "applied_customizations": mods,
        },
        mesh_stats=mesh_stats,
        generation_status="completed",
        version=max_ver + 1,
        is_original=False,
    )
    db.add(new_model)

    cust = Customization(
        model_id=base_model.id,
        modification_data=mods,
        resulting_glb_url=exports["glb_url"],
    )
    db.add(cust)
    db.commit()
    db.refresh(new_model)

    return {
        "model_id": new_model.id,
        "base_model_id": base_model.id,
        "version": new_model.version,
        "glb_url": new_model.glb_url,
        "gltf_url": new_model.gltf_url,
        "obj_url": new_model.obj_url,
        "preview_url": new_model.preview_url,
        "render_urls": new_model.render_urls,
        "texture_urls": new_model.texture_urls,
        "avatar_config": new_model.avatar_config,
        "garment_metadata": new_model.garment_metadata,
        "mesh_stats": new_model.mesh_stats,
    }
