from typing import Any, Dict
import numpy as np
from app.ai_models.pose_estimation.pose_adapter import get_pose_adapter


def estimate_human_pose(
    image_rgb: np.ndarray,
    foreground_mask: np.ndarray,
    skin_mask: np.ndarray,
    is_sketch: bool = False,
) -> Dict[str, Any]:
    adapter = get_pose_adapter()
    return adapter.estimate_pose(
        image_rgb=image_rgb,
        foreground_mask=foreground_mask,
        skin_mask=skin_mask,
        is_sketch=is_sketch,
    )
