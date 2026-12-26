import uuid
from pathlib import Path
from typing import Any, Dict
from PIL import Image
import numpy as np
from app.ai_models.segmentation.sam2_adapter import get_segmentation_adapter
from app.config import settings


def segment_clothing_and_subject(image_rgb: np.ndarray, project_id: str = "shared") -> Dict[str, Any]:
    """
    Runs modular foreground + garment segmentation and persists transparent cutout
    and garment mask PNGs for inspection and texture projection.
    """
    adapter = get_segmentation_adapter()
    seg = adapter.segment(image_rgb)

    out_dir = settings.textures_dir / project_id
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = uuid.uuid4().hex[:10]

    cutout_path = out_dir / f"cutout_{tag}.png"
    garment_mask_path = out_dir / f"garment_mask_{tag}.png"

    Image.fromarray(seg["cutout_rgba"], mode="RGBA").save(cutout_path, format="PNG")
    Image.fromarray(seg["garment_mask"], mode="L").save(garment_mask_path, format="PNG")

    seg["segmentation_url"] = f"/storage/{cutout_path.relative_to(settings.storage_path).as_posix()}"
    seg["garment_mask_url"] = f"/storage/{garment_mask_path.relative_to(settings.storage_path).as_posix()}"
    return seg
