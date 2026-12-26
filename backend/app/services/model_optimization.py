import math
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import trimesh
from PIL import Image
from pygltflib import GLTF2
from app.config import settings


def optimize_and_validate_scene(scene: trimesh.Scene) -> Dict[str, Any]:
    """Compute mesh statistics and validate every geometry in the scene."""
    total_verts = 0
    total_faces = 0
    part_names: List[str] = []

    for name, geom in scene.geometry.items():
        if isinstance(geom, trimesh.Trimesh):
            geom.fix_normals()
            total_verts += int(len(geom.vertices))
            total_faces += int(len(geom.faces))
            part_names.append(name)

    bounds = scene.bounds
    dims = (bounds[1] - bounds[0]).tolist() if bounds is not None else [0.5, 1.75, 0.35]
    return {
        "vertex_count": total_verts,
        "face_count": total_faces,
        "sub_meshes": part_names,
        "bounding_box_meters": [round(float(d), 3) for d in dims],
        "is_valid": total_verts > 100 and total_faces > 100,
    }


def _render_scene_view_png(
    scene: trimesh.Scene,
    out_path: Path,
    yaw_deg: float = 0.0,
    pitch_deg: float = 6.0,
    width: int = 720,
    height: int = 960,
    transparent_bg: bool = False,
) -> Path:
    """
    Fast, dependency-free software PBR/Lambertian z-buffered 3D mesh rasterizer in NumPy.
    Renders actual textured 3D vertices & triangles from any camera angle (Front, Back,
    Side, 3/4) onto either a crisp White/Ivory Studio backdrop or Transparent RGBA PNG.
    """
    # Collect meshes and textures
    draw_items: List[Tuple[np.ndarray, np.ndarray, Optional[np.ndarray], np.ndarray, Optional[np.ndarray]]] = []
    for _, geom in scene.geometry.items():
        if not isinstance(geom, trimesh.Trimesh) or len(geom.faces) == 0:
            continue
        verts = np.asarray(geom.vertices, dtype=np.float32)
        faces = np.asarray(geom.faces, dtype=np.int32)
        normals = np.asarray(geom.vertex_normals, dtype=np.float32)
        uv = None
        tex_arr = None
        base_col = np.array([216, 210, 202], dtype=np.float32)
        if hasattr(geom.visual, "material") and geom.visual.material is not None:
            mat = geom.visual.material
            if getattr(mat, "baseColorFactor", None) is not None:
                f = np.asarray(mat.baseColorFactor, dtype=np.float32)
                if len(f) >= 3:
                    base_col = np.clip(f[:3] * (255.0 if f.max() <= 1.05 else 1.0), 0, 255)
            if getattr(mat, "baseColorTexture", None) is not None:
                tex_arr = np.asarray(mat.baseColorTexture.convert("RGB"), dtype=np.float32)
                if hasattr(geom.visual, "uv") and geom.visual.uv is not None and len(geom.visual.uv) == len(verts):
                    uv = np.asarray(geom.visual.uv, dtype=np.float32)
        draw_items.append((verts, faces, uv, base_col, tex_arr))

    if not draw_items:
        img = Image.new("RGBA", (width, height), (255, 255, 255, 0 if transparent_bg else 255))
        img.save(out_path, format="PNG")
        return out_path

    all_v = np.vstack([d[0] for d in draw_items])
    bmin, bmax = all_v.min(axis=0), all_v.max(axis=0)
    center = (bmin + bmax) * 0.5
    span_y = max(0.5, float(bmax[1] - bmin[1]))

    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    ry = np.array([
        [math.cos(yaw), 0.0, math.sin(yaw)],
        [0.0, 1.0, 0.0],
        [-math.sin(yaw), 0.0, math.cos(yaw)],
    ], dtype=np.float32)
    rx = np.array([
        [1.0, 0.0, 0.0],
        [0.0, math.cos(pitch), -math.sin(pitch)],
        [0.0, math.sin(pitch), math.cos(pitch)],
    ], dtype=np.float32)
    rot = rx @ ry

    scale = (height * 0.80) / span_y
    cx_scr, cy_scr = width * 0.5, height * 0.51

    # Canvas & Z-buffer
    if transparent_bg:
        canvas = np.zeros((height, width, 4), dtype=np.uint8)
    else:
        # Soft luxury studio gradient
        gy = np.linspace(252, 240, height, dtype=np.uint8)[:, None]
        canvas_rgb = np.repeat(gy[:, :, None], width, axis=1)
        canvas_rgb = np.repeat(canvas_rgb, 3, axis=2)
        canvas = np.dstack([canvas_rgb, np.full((height, width), 255, dtype=np.uint8)])

    zbuf = np.full((height, width), -1e9, dtype=np.float32)
    key_light = np.array([0.38, 0.55, 0.74], dtype=np.float32)
    key_light /= np.linalg.norm(key_light)
    fill_light = np.array([-0.55, 0.25, 0.45], dtype=np.float32)
    fill_light /= np.linalg.norm(fill_light)

    # Painter + triangle bounding-box vectorized barycentric rasterizer (ultra fast for 15k tris)
    for verts, faces, uv, base_col, tex_arr in draw_items:
        v_rot = (verts - center) @ rot.T
        sx = v_rot[:, 0] * scale + cx_scr
        sy = -v_rot[:, 1] * scale + cy_scr
        sz = v_rot[:, 2]

        v0 = v_rot[faces[:, 0]]
        v1 = v_rot[faces[:, 1]]
        v2 = v_rot[faces[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn_len = np.linalg.norm(fn, axis=1, keepdims=True) + 1e-8
        fn = fn / fn_len

        # Keep front-facing triangles + double-sided thin cloth
        # Sort back-to-front per triangle centroid for clean overlap + zbuffer check
        tri_z = (sz[faces[:, 0]] + sz[faces[:, 1]] + sz[faces[:, 2]]) / 3.0
        order = np.argsort(tri_z)

        # Studio two-point lighting per face
        n_for_light = np.where(fn[:, 2:3] >= 0, fn, -fn)
        diff1 = np.clip(n_for_light @ key_light, 0.0, 1.0)
        diff2 = np.clip(n_for_light @ fill_light, 0.0, 1.0)
        shade = np.clip(0.38 + 0.58 * diff1 + 0.22 * diff2, 0.25, 1.15)

        if tex_arr is not None and uv is not None:
            th, tw = tex_arr.shape[:2]
            tri_uv = (uv[faces[:, 0]] + uv[faces[:, 1]] + uv[faces[:, 2]]) / 3.0
            tx = np.clip((tri_uv[:, 0] * (tw - 1)).astype(np.int32), 0, tw - 1)
            ty = np.clip(((1.0 - tri_uv[:, 1]) * (th - 1)).astype(np.int32), 0, th - 1)
            tri_col = tex_arr[ty, tx] * shade[:, None]
        else:
            tri_col = base_col[None, :] * shade[:, None]
        tri_col = np.clip(tri_col, 0, 255).astype(np.uint8)

        x0 = sx[faces[:, 0]]
        y0 = sy[faces[:, 0]]
        x1 = sx[faces[:, 1]]
        y1 = sy[faces[:, 1]]
        x2 = sx[faces[:, 2]]
        y2 = sy[faces[:, 2]]

        for idx in order:
            ax, ay = x0[idx], y0[idx]
            bx, by = x1[idx], y1[idx]
            cx, cy = x2[idx], y2[idx]
            minx = max(0, int(math.floor(min(ax, bx, cx))))
            maxx = min(width - 1, int(math.ceil(max(ax, bx, cx))))
            miny = max(0, int(math.floor(min(ay, by, cy))))
            maxy = min(height - 1, int(math.ceil(max(ay, by, cy))))
            if minx > maxx or miny > maxy:
                continue

            denom = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(denom) < 1e-5:
                continue

            px = np.arange(minx, maxx + 1, dtype=np.float32)[None, :]
            py = np.arange(miny, maxy + 1, dtype=np.float32)[:, None]
            w0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / denom
            w1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / denom
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
            if not inside.any():
                continue

            z_interp = w0 * sz[faces[idx, 0]] + w1 * sz[faces[idx, 1]] + w2 * sz[faces[idx, 2]]
            patch_z = zbuf[miny:maxy + 1, minx:maxx + 1]
            vis = inside & (z_interp > patch_z)
            if not vis.any():
                continue

            patch_z[vis] = z_interp[vis]
            patch_c = canvas[miny:maxy + 1, minx:maxx + 1]
            patch_c[vis, :3] = tri_col[idx]
            patch_c[vis, 3] = 255

    Image.fromarray(canvas, mode="RGBA").save(out_path, format="PNG")
    return out_path


def export_model_assets(
    scene: trimesh.Scene,
    project_id: str,
    model_id: str,
    formats: Optional[List[str]] = None,
    png_views: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Exports validated 3D assets (GLB, GLTF, OBJ+MTL) and real 3D studio PNG renders
    from the fitted scene, returning only paths that passed file validation.
    """
    formats = [f.lower() for f in (formats or ["glb", "gltf", "obj", "png"])]
    png_views = png_views or ["front", "back", "side", "three_quarter", "white_studio", "transparent"]

    model_dir = settings.models_dir / project_id / model_id
    preview_dir = settings.previews_dir / project_id / model_id
    model_dir.mkdir(parents=True, exist_ok=True)
    preview_dir.mkdir(parents=True, exist_ok=True)

    def _url(p: Path) -> str:
        return f"/storage/{p.relative_to(settings.storage_path).as_posix()}"

    result: Dict[str, Any] = {
        "glb_url": None,
        "gltf_url": None,
        "obj_url": None,
        "mtl_url": None,
        "preview_url": None,
        "render_urls": {},
        "validated": {},
    }

    if "glb" in formats:
        glb_path = model_dir / f"fashion_model_{model_id}.glb"
        glb_bytes = scene.export(file_type="glb")
        glb_path.write_bytes(glb_bytes)
        # Validate GLB binary via pygltflib
        gltf_obj = GLTF2().load_binary(str(glb_path))
        if glb_path.exists() and glb_path.stat().st_size > 512 and len(gltf_obj.meshes) >= 1:
            result["glb_url"] = _url(glb_path)
            result["validated"]["glb"] = {
                "valid": True,
                "size_bytes": glb_path.stat().st_size,
                "meshes": len(gltf_obj.meshes),
                "materials": len(gltf_obj.materials),
            }

    if "gltf" in formats:
        gltf_path = model_dir / f"fashion_model_{model_id}.gltf"
        gltf_data = scene.export(file_type="gltf")
        if isinstance(gltf_data, dict):
            for fname, content in gltf_data.items():
                target = model_dir / fname
                if isinstance(content, (bytes, bytearray)):
                    target.write_bytes(content)
                else:
                    target.write_text(str(content), encoding="utf-8")
            # Trimesh returns model.gltf key in dict
            main_gltf = model_dir / "model.gltf"
            if main_gltf.exists():
                main_gltf.replace(gltf_path)
        elif isinstance(gltf_data, (bytes, bytearray)):
            gltf_path.write_bytes(gltf_data)
        if gltf_path.exists() and gltf_path.stat().st_size > 200:
            result["gltf_url"] = _url(gltf_path)
            result["validated"]["gltf"] = {"valid": True, "size_bytes": gltf_path.stat().st_size}

    if "obj" in formats:
        obj_path = model_dir / f"fashion_model_{model_id}.obj"
        mtl_path = model_dir / f"material.mtl"
        merged = trimesh.util.concatenate([
            g for g in scene.geometry.values() if isinstance(g, trimesh.Trimesh)
        ])
        obj_str = trimesh.exchange.obj.export_obj(merged, include_texture=True, mtl_name="material.mtl")
        if isinstance(obj_str, tuple):
            obj_text, mtl_dict = obj_str
            obj_path.write_text(obj_text, encoding="utf-8")
            if isinstance(mtl_dict, dict):
                for mname, mcontent in mtl_dict.items():
                    t = model_dir / mname
                    if isinstance(mcontent, (bytes, bytearray)):
                        t.write_bytes(mcontent)
                    else:
                        t.write_text(str(mcontent), encoding="utf-8")
        else:
            obj_path.write_text(str(obj_str), encoding="utf-8")

        if obj_path.exists() and obj_path.stat().st_size > 200:
            result["obj_url"] = _url(obj_path)
            if mtl_path.exists():
                result["mtl_url"] = _url(mtl_path)
            result["validated"]["obj"] = {"valid": True, "size_bytes": obj_path.stat().st_size}

    if "png" in formats:
        view_presets = {
            "front": (0.0, 5.0, False),
            "back": (180.0, 5.0, False),
            "side": (90.0, 5.0, False),
            "three_quarter": (38.0, 8.0, False),
            "white_studio": (18.0, 6.0, False),
            "transparent": (18.0, 6.0, True),
        }
        for view in png_views:
            if view not in view_presets:
                continue
            yaw, pitch, is_trans = view_presets[view]
            out_png = preview_dir / f"render_{view}_{uuid.uuid4().hex[:6]}.png"
            _render_scene_view_png(
                scene,
                out_png,
                yaw_deg=yaw,
                pitch_deg=pitch,
                width=640,
                height=860,
                transparent_bg=is_trans,
            )
            if out_png.exists() and out_png.stat().st_size > 500:
                result["render_urls"][view] = _url(out_png)
        result["preview_url"] = result["render_urls"].get("three_quarter") or result["render_urls"].get("front")
        result["validated"]["png"] = {"valid": len(result["render_urls"]) > 0, "views": list(result["render_urls"].keys())}

    return result
