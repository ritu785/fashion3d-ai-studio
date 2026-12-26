import uuid
from pathlib import Path
from typing import Any, Dict, Optional
import cv2
import numpy as np
from PIL import Image
from app.config import settings


def _apply_tint_shift(img_rgb: np.ndarray, mask: np.ndarray, target_hex: str) -> np.ndarray:
    """
    Re-colors garment texture toward target_hex while preserving luminance shading,
    embroidery micro-contrast, and woven folds!
    """
    c = target_hex.lstrip("#")
    if len(c) != 6:
        return img_rgb
    tgt_rgb = np.array([int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)], dtype=np.uint8)
    tgt_hsv = cv2.cvtColor(tgt_rgb.reshape(1, 1, 3), cv2.COLOR_RGB2HSV)[0, 0]

    hsv = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    fg = mask > 80
    if fg.sum() == 0:
        fg = np.ones(img_rgb.shape[:2], dtype=bool)

    hsv[:, :, 0][fg] = float(tgt_hsv[0])
    # Blend saturation gently so highlights/gold embroidery aren't washed out
    hsv[:, :, 1][fg] = np.clip(0.35 * hsv[:, :, 1][fg] + 0.65 * float(tgt_hsv[1]), 0, 255)
    # Shift brightness slightly toward target lightness while preserving fold contrast
    src_v_mean = max(30.0, float(np.mean(hsv[:, :, 2][fg])))
    v_ratio = np.clip(float(tgt_hsv[2]) / src_v_mean, 0.45, 1.85)
    hsv[:, :, 2][fg] = np.clip(hsv[:, :, 2][fg] * (0.45 + 0.55 * v_ratio), 12, 250)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def generate_pbr_fabric_textures(
    image_rgb: np.ndarray,
    garment_mask: np.ndarray,
    analysis: Dict[str, Any],
    project_id: str,
    customization: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Generates real 1024x1024 PBR texture maps for the 3D garment:
    - Left UV half (x: 0..512): Perspective-cropped, hole-inpainted projection of the
      actual uploaded garment photo pixels (preserving prints, embroidery, borders!).
    - Right UV half (x: 512..1024): Seamlessly tiled / mirrored back fabric texture
      synthesized from the garment core + matching hemline border band.
    - Normal map (tangent space) combining woven micro-texture + extracted embroidery relief.
    - Roughness & Metallic maps calibrated to the detected/customized fabric class.
    """
    tex_size = 1024
    half_w = tex_size // 2

    # Optional color customization tint
    working_rgb = image_rgb.copy()
    if customization and customization.get("fabric_color"):
        working_rgb = _apply_tint_shift(working_rgb, garment_mask, customization["fabric_color"])

    ys, xs = np.where(garment_mask > 127)
    if len(ys) < 40:
        crop_rgb = cv2.resize(working_rgb, (half_w, tex_size), interpolation=cv2.INTER_CUBIC)
        crop_mask = np.full((tex_size, half_w), 255, dtype=np.uint8)
    else:
        y_min, y_max = int(ys.min()), int(ys.max())
        x_min, x_max = int(xs.min()), int(xs.max())
        sub_rgb = working_rgb[y_min:y_max + 1, x_min:x_max + 1]
        sub_mask = garment_mask[y_min:y_max + 1, x_min:x_max + 1]

        # Fill outside-mask background with median garment color + Telea inpaint at edges
        fg_pixels = sub_rgb[sub_mask > 127]
        fill_col = np.median(fg_pixels, axis=0).astype(np.uint8) if len(fg_pixels) else np.array([180, 170, 160], dtype=np.uint8)
        cleaned = sub_rgb.copy()
        bg_holes = sub_mask <= 127
        cleaned[bg_holes] = fill_col
        # Smooth edge transition via border dilation inpaint
        edge_band = cv2.dilate((bg_holes.astype(np.uint8) * 255), np.ones((7, 7), np.uint8)) - (sub_mask <= 127).astype(np.uint8) * 255
        if edge_band.sum() > 0:
            cleaned = cv2.inpaint(cleaned, (sub_mask <= 127).astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA)

        crop_rgb = cv2.resize(cleaned, (half_w, tex_size), interpolation=cv2.INTER_CUBIC)
        crop_mask = cv2.resize(sub_mask, (half_w, tex_size), interpolation=cv2.INTER_NEAREST)

    # Synthesize seamless back texture on right UV half from front core + matching border
    # Mirror horizontally + blend vertical core patch so back matches front fabric & border!
    front_mirrored = cv2.flip(crop_rgb, 1)
    # Soften extreme front neckline shadow at top 18% of back half using central fabric patch
    core_patch = crop_rgb[int(tex_size * 0.28): int(tex_size * 0.62), int(half_w * 0.24): int(half_w * 0.76)]
    tiled_core = cv2.resize(core_patch, (half_w, tex_size), interpolation=cv2.INTER_CUBIC)
    back_rgb = cv2.addWeighted(front_mirrored, 0.48, tiled_core, 0.52, 0)
    back_rgb = cv2.bilateralFilter(back_rgb, d=5, sigmaColor=24, sigmaSpace=24)
    # Keep bottom decorative border (bottom 14%) consistent across front & back
    border_start = int(tex_size * 0.85)
    back_rgb[border_start:, :] = cv2.addWeighted(front_mirrored[border_start:, :], 0.80, back_rgb[border_start:, :], 0.20, 0)

    albedo = np.hstack([crop_rgb, back_rgb])
    # Subtle Gaussian feather across center UV seam so front-back side seams stay smooth
    seam_band = albedo[:, half_w - 6: half_w + 6, :].copy()
    albedo[:, half_w - 6: half_w + 6, :] = cv2.GaussianBlur(seam_band, (5, 5), 1.5)

    # Subtle fabric weave micro-texture + embroidery relief -> Tangent-space Normal Map
    gray = cv2.cvtColor(albedo, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    yy, xx = np.mgrid[0:tex_size, 0:tex_size]
    weave = (0.015 * np.sin(xx * 1.4) * np.cos(yy * 1.4)).astype(np.float32)
    height_field = (gray * 0.32 + weave).astype(np.float32)

    dx = cv2.Sobel(height_field, cv2.CV_32F, 1, 0, ksize=3) * 2.4
    dy = cv2.Sobel(height_field, cv2.CV_32F, 0, 1, ksize=3) * 2.4
    nz = np.ones_like(dx)
    norm = np.sqrt(dx * dx + dy * dy + nz * nz) + 1e-6
    nx_u8 = np.clip((-dx / norm * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    ny_u8 = np.clip((-dy / norm * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    nz_u8 = np.clip((nz / norm * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    normal_map = np.stack([nx_u8, ny_u8, nz_u8], axis=2)

    # Roughness & Metallic maps calibrated to fabric class
    fabric = analysis.get("fabric_estimates", {})
    fabric_name = ((customization or {}).get("fabric_material") or fabric.get("primary_fabric", "")).lower()
    base_rough = float(fabric.get("roughness", 0.58))
    if "silk" in fabric_name or "satin" in fabric_name:
        base_rough = 0.28
    elif "velvet" in fabric_name:
        base_rough = 0.65
    elif "denim" in fabric_name or "cotton" in fabric_name or "linen" in fabric_name:
        base_rough = 0.82
    elif "chiffon" in fabric_name or "georgette" in fabric_name or "organza" in fabric_name:
        base_rough = 0.46

    # Local metallic detection (gold/silver zari & sequins become shiny metallic)
    hsv_alb = cv2.cvtColor(albedo, cv2.COLOR_RGB2HSV)
    gold_px = (hsv_alb[:, :, 0] >= 14) & (hsv_alb[:, :, 0] <= 36) & (hsv_alb[:, :, 1] >= 75) & (hsv_alb[:, :, 2] >= 135)
    metallic_arr = np.where(gold_px, 195, 8).astype(np.uint8)
    roughness_arr = np.clip(
        base_rough * 255.0 - metallic_arr * 0.45 + (gray - 0.5) * 28.0,
        24,
        245,
    ).astype(np.uint8)

    # glTF metallicRoughness texture packs Roughness in G channel, Metallic in B channel
    mr_rgb = np.stack([np.full_like(roughness_arr, 255), roughness_arr, metallic_arr], axis=2)

    out_dir = settings.textures_dir / project_id
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = uuid.uuid4().hex[:10]

    albedo_path = out_dir / f"albedo_{tag}.png"
    normal_path = out_dir / f"normal_{tag}.png"
    rough_path = out_dir / f"roughness_{tag}.png"
    metal_path = out_dir / f"metallic_{tag}.png"
    mr_path = out_dir / f"metallic_roughness_{tag}.png"

    Image.fromarray(albedo, mode="RGB").save(albedo_path, format="PNG")
    Image.fromarray(normal_map, mode="RGB").save(normal_path, format="PNG")
    Image.fromarray(roughness_arr, mode="L").save(rough_path, format="PNG")
    Image.fromarray(metallic_arr, mode="L").save(metal_path, format="PNG")
    Image.fromarray(mr_rgb, mode="RGB").save(mr_path, format="PNG")

    def _url(p: Path) -> str:
        return f"/storage/{p.relative_to(settings.storage_path).as_posix()}"

    return {
        "albedo_path": str(albedo_path),
        "normal_path": str(normal_path),
        "roughness_path": str(rough_path),
        "metallic_path": str(metal_path),
        "metallic_roughness_path": str(mr_path),
        "texture_urls": {
            "albedo": _url(albedo_path),
            "normal": _url(normal_path),
            "roughness": _url(rough_path),
            "metallic": _url(metal_path),
            "metallic_roughness": _url(mr_path),
        },
        "base_roughness": round(base_rough, 2),
        "has_metallic_trim": bool(gold_px.mean() > 0.02),
    }
