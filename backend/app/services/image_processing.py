from pathlib import Path
from typing import Any, Dict, Tuple
import cv2
import numpy as np
from PIL import Image, ImageOps


def load_image_rgb(image_path: Path, max_working_dim: int = 1024) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Load an image safely as RGB numpy array, resize working copy for fast CV processing
    while preserving original dimensions & computing real exposure/sharpness metrics.
    """
    pil_img = Image.open(image_path)
    pil_img = ImageOps.exif_transpose(pil_img)
    orig_w, orig_h = pil_img.size

    if pil_img.mode == "RGBA":
        bg = Image.new("RGB", pil_img.size, (248, 246, 242))
        bg.paste(pil_img, mask=pil_img.split()[3])
        pil_rgb = bg
    else:
        pil_rgb = pil_img.convert("RGB")

    # Compute quality diagnostics on working size
    scale = min(1.0, max_working_dim / float(max(orig_w, orig_h)))
    work_w = max(64, int(round(orig_w * scale)))
    work_h = max(64, int(round(orig_h * scale)))
    if scale < 1.0:
        pil_work = pil_rgb.resize((work_w, work_h), Image.Resampling.LANCZOS)
    else:
        pil_work = pil_rgb

    rgb = np.array(pil_work, dtype=np.uint8)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    mean_brightness = float(np.mean(gray))
    contrast_std = float(np.std(gray))
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    is_low_light = mean_brightness < 68.0
    is_overexposed = mean_brightness > 238.0 and contrast_std < 28.0
    is_blurry = laplacian_var < 35.0

    quality = {
        "original_width": orig_w,
        "original_height": orig_h,
        "working_width": work_w,
        "working_height": work_h,
        "mean_brightness": round(mean_brightness, 2),
        "contrast_std": round(contrast_std, 2),
        "sharpness_score": round(laplacian_var, 2),
        "is_low_light": is_low_light,
        "is_overexposed": is_overexposed,
        "is_blurry": is_blurry,
        "quality_grade": "Good" if (not is_low_light and not is_blurry) else "Fair (Limited Lighting/Clarity)",
    }

    # Mild CLAHE illumination boost copy for low-light CV analysis (never alters color ratios harshly)
    if is_low_light:
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        lab[:, :, 0] = clahe.apply(lab[:, :, 0])
        rgb_enhanced = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
        return rgb_enhanced, {**quality, "low_light_enhanced": True, "raw_rgb": rgb}

    return rgb, {**quality, "low_light_enhanced": False}
