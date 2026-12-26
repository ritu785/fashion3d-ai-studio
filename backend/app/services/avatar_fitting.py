from typing import Any, Dict
import numpy as np
import trimesh
from PIL import Image


def fit_garment_to_avatar(
    body_data: Dict[str, Any],
    garment_data: Dict[str, Any],
    texture_data: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Fits reconstructed 3D garment sub-meshes onto the 3D human avatar:
    1. Resolves any torso/hip body penetration by ensuring minimum radial ease clearance.
    2. Attaches generated PBR textures (albedo, normal, metallicRoughness, doubleSided)
       to every garment sub-mesh while preserving each sub-mesh's UV coordinates.
    3. Builds a named multi-node Trimesh Scene (AvatarBody, AvatarHair, GarmentPrimary, etc.).
    """
    body_profile = body_data["body_profile"]
    torso_rings = body_profile["torso_rings"]
    ys_ref = np.array([r["y"] for r in torso_rings])
    rxs_ref = np.array([r["rx"] for r in torso_rings])
    rzs_ref = np.array([r["rz"] for r in torso_rings])
    cxs_ref = np.array([r["cx"] for r in torso_rings])
    czs_ref = np.array([r["cz"] for r in torso_rings])

    albedo_img = Image.open(texture_data["albedo_path"]).convert("RGBA")
    normal_img = Image.open(texture_data["normal_path"]).convert("RGB")
    mr_img = Image.open(texture_data["metallic_roughness_path"]).convert("RGB")

    garment_material = trimesh.visual.material.PBRMaterial(
        name="GarmentFabricPBR",
        baseColorTexture=albedo_img,
        normalTexture=normal_img,
        metallicRoughnessTexture=mr_img,
        baseColorFactor=[1.0, 1.0, 1.0, 1.0],
        metallicFactor=0.25 if texture_data.get("has_metallic_trim") else 0.05,
        roughnessFactor=float(texture_data.get("base_roughness", 0.58)),
        doubleSided=True,
    )

    scene = trimesh.Scene()
    scene.add_geometry(body_data["body_mesh"], node_name="AvatarBody", geom_name="AvatarBody")
    if body_data.get("hair_mesh") is not None:
        scene.add_geometry(body_data["hair_mesh"], node_name="AvatarHair", geom_name="AvatarHair")

    fitted_sub_meshes: Dict[str, trimesh.Trimesh] = {}
    min_clearance = 0.008  # 8mm clearance above skin surface

    for name, mesh in garment_data["sub_meshes"].items():
        m = mesh.copy()
        if name == "GarmentPrimary":
            # Push any torso-intersecting vertices cleanly outside the avatar envelope
            verts = m.vertices.copy()
            vy = verts[:, 1]
            in_torso = (vy >= ys_ref[0]) & (vy <= ys_ref[-1])
            if in_torso.any():
                rx_b = np.interp(vy[in_torso], ys_ref, rxs_ref) + min_clearance
                rz_b = np.interp(vy[in_torso], ys_ref, rzs_ref) + min_clearance
                cx_b = np.interp(vy[in_torso], ys_ref, cxs_ref)
                cz_b = np.interp(vy[in_torso], ys_ref, czs_ref)

                dx = verts[in_torso, 0] - cx_b
                dz = verts[in_torso, 2] - cz_b
                ell_norm = np.sqrt((dx / np.maximum(1e-4, rx_b)) ** 2 + (dz / np.maximum(1e-4, rz_b)) ** 2)
                penetrating = ell_norm < 1.0
                if penetrating.any():
                    scale = 1.02 / np.maximum(0.1, ell_norm[penetrating])
                    idx_all = np.where(in_torso)[0][penetrating]
                    verts[idx_all, 0] = cx_b[penetrating] + dx[penetrating] * scale
                    verts[idx_all, 2] = cz_b[penetrating] + dz[penetrating] * scale
                m.vertices = verts

        uv = m.visual.uv if hasattr(m.visual, "uv") and m.visual.uv is not None else np.zeros((len(m.vertices), 2))
        m.visual = trimesh.visual.TextureVisuals(uv=uv, material=garment_material)
        m.fix_normals()
        fitted_sub_meshes[name] = m
        scene.add_geometry(m, node_name=name, geom_name=name)

    return {
        "scene": scene,
        "fitted_sub_meshes": fitted_sub_meshes,
        "avatar_mesh": body_data["body_mesh"],
    }
