import os
import shutil
from pathlib import Path
from typing import Any, Dict
from app.config import settings


def get_ai_stack_capabilities() -> Dict[str, Any]:
    """
    Reports live availability of modular AI / 3D reconstruction backends
    (local CPU/GPU CV pipeline vs optional SMPL, TRELLIS, Hunyuan3D, SAM2, Blender).
    """
    has_smpl = bool(settings.SMPL_MODEL_DIR and Path(settings.SMPL_MODEL_DIR).exists())
    has_sam2 = bool(settings.SAM2_CHECKPOINT_PATH and Path(settings.SAM2_CHECKPOINT_PATH).exists())
    has_blender = bool(
        (settings.BLENDER_EXECUTABLE and Path(settings.BLENDER_EXECUTABLE).exists())
        or shutil.which("blender")
    )

    has_torch = False
    has_cuda = False
    try:
        import torch  # noqa: F401
        has_torch = True
        has_cuda = bool(torch.cuda.is_available())
    except ImportError:
        pass

    return {
        "active_pipeline": {
            "segmentation": settings.SEGMENTATION_BACKEND,
            "pose_estimation": settings.POSE_BACKEND,
            "reconstruction": settings.RECONSTRUCTION_BACKEND,
        },
        "hardware": {
            "torch_installed": has_torch,
            "cuda_gpu_available": has_cuda,
            "execution_device": "cuda" if has_cuda else "cpu",
        },
        "optional_integrations": {
            "sam2": {
                "ready": has_sam2,
                "requirement": "SAM 2 checkpoint + GPU recommended (Apache-2.0)",
            },
            "smpl_body": {
                "ready": has_smpl,
                "requirement": "SMPL/SMPL-X model weights in SMPL_MODEL_DIR (academic/commercial license from MPI)",
            },
            "trellis_3d": {
                "ready": has_cuda and bool(os.environ.get("ENABLE_TRELLIS")),
                "model_id": settings.TRELLIS_MODEL_ID,
                "requirement": "CUDA GPU >= 16GB VRAM + diffusers/TRELLIS repo",
            },
            "hunyuan3d_2": {
                "ready": has_cuda and bool(os.environ.get("ENABLE_HUNYUAN3D")),
                "model_id": settings.HUNYUAN3D_MODEL_ID,
                "requirement": "CUDA GPU >= 16GB VRAM + Hunyuan3D-2 weights",
            },
            "blender_cli": {
                "ready": has_blender,
                "requirement": "Blender 3.6+ CLI for headless cloth simulation / Cycles rendering",
            },
        },
    }
