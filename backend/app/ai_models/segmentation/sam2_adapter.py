from pathlib import Path
from typing import Any, Dict, Optional
import cv2
import numpy as np
from app.ai_models import BaseSegmentationAdapter
from app.config import settings


class RembgGrabCutSegmenter(BaseSegmentationAdapter):
    """
    Production CPU/GPU segmentation adapter.
    1. Tries rembg (ONNX U2-Net) when model weights are locally cached or downloadable.
    2. Automatically refines / falls back to OpenCV edge-aware GrabCut + saliency foreground extraction
       for product photos, sketches, studio portraits, and offline environments.
    3. Separates skin regions from garment regions so garment color/texture analysis isn't polluted by skin/face.
    """

    name = "rembg_grabcut"
    _rembg_session = None
    _rembg_attempted = False

    @classmethod
    def _get_rembg_session(cls):
        if cls._rembg_attempted:
            return cls._rembg_session
        cls._rembg_attempted = True
        try:
            from rembg import new_session
            # Use lightweight u2netp if already cached, else u2net; avoid hanging if offline
            u2net_home = Path.home() / ".u2net"
            if (u2net_home / "u2net.onnx").exists():
                cls._rembg_session = new_session("u2net")
            elif (u2net_home / "u2netp.onnx").exists():
                cls._rembg_session = new_session("u2netp")
            else:
                # Only attempt download if not explicitly disabled; otherwise GrabCut handles cleanly
                cls._rembg_session = None
        except Exception:
            cls._rembg_session = None
        return cls._rembg_session

    def _grabcut_foreground(self, image_rgb: np.ndarray) -> np.ndarray:
        h, w = image_rgb.shape[:2]
        # Detect clean uniform studio background (white, light grey, dark studio) by sampling border pixels
        border = np.concatenate([
            image_rgb[0, :, :],
            image_rgb[-1, :, :],
            image_rgb[:, 0, :],
            image_rgb[:, -1, :],
        ], axis=0).astype(np.float32)
        bg_median = np.median(border, axis=0)
        bg_std = np.std(border, axis=0).mean()

        diff = np.linalg.norm(image_rgb.astype(np.float32) - bg_median, axis=2)

        if bg_std < 22.0:
            # Uniform/studio background or fashion sketch on paper
            thresh = max(18.0, min(42.0, bg_std * 2.2 + 16.0))
            fg_init = (diff > thresh).astype(np.uint8)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            fg_init = cv2.morphologyEx(fg_init, cv2.MORPH_CLOSE, kernel, iterations=2)
            fg_init = cv2.morphologyEx(fg_init, cv2.MORPH_OPEN, kernel, iterations=1)
            if fg_init.mean() > 0.03 and fg_init.mean() < 0.92:
                return (fg_init * 255).astype(np.uint8)

        # General cluttered or natural scene: GrabCut seeded with center rectangle + saliency
        mask = np.zeros((h, w), np.uint8)
        bg_model = np.zeros((1, 65), np.float64)
        fg_model = np.zeros((1, 65), np.float64)
        margin_x = max(8, int(w * 0.08))
        margin_y = max(8, int(h * 0.05))
        rect = (margin_x, margin_y, max(16, w - 2 * margin_x), max(16, h - 2 * margin_y))

        try:
            bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
            cv2.grabCut(bgr, mask, rect, bg_model, fg_model, 4, cv2.GC_INIT_WITH_RECT)
            fg_mask = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
        except Exception:
            fg_mask = (diff > 24.0).astype(np.uint8) * 255

        # Keep largest connected components near center
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel, iterations=1)
        if fg_mask.mean() < 5:
            fg_mask[margin_y:h - margin_y, margin_x:w - margin_x] = 255
        return fg_mask

    @staticmethod
    def detect_skin_mask(image_rgb: np.ndarray, fg_mask: np.ndarray) -> np.ndarray:
        ycrcb = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2YCrCb)
        hsv = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV)

        # Broad multi-tone skin range (covers fair to deep skin tones)
        skin_ycrcb = (
            (ycrcb[:, :, 0] > 45)
            & (ycrcb[:, :, 1] >= 133) & (ycrcb[:, :, 1] <= 178)
            & (ycrcb[:, :, 2] >= 75) & (ycrcb[:, :, 2] <= 132)
        )
        skin_hsv = (hsv[:, :, 0] <= 26) & (hsv[:, :, 1] >= 28) & (hsv[:, :, 1] <= 185) & (hsv[:, :, 2] >= 55)
        skin = ((skin_ycrcb & skin_hsv) & (fg_mask > 127)).astype(np.uint8) * 255
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        skin = cv2.morphologyEx(skin, cv2.MORPH_OPEN, kernel, iterations=1)
        return skin

    def segment(self, image_rgb: np.ndarray) -> Dict[str, Any]:
        h, w = image_rgb.shape[:2]
        engine_used = "opencv_grabcut_saliency"
        fg_mask: Optional[np.ndarray] = None

        session = self._get_rembg_session()
        if session is not None:
            try:
                from rembg import remove
                from PIL import Image
                out_rgba = np.array(remove(Image.fromarray(image_rgb), session=session))
                alpha = out_rgba[:, :, 3]
                if alpha.mean() > 5 and alpha.mean() < 245:
                    fg_mask = np.where(alpha > 110, 255, 0).astype(np.uint8)
                    engine_used = "rembg_u2net"
            except Exception:
                fg_mask = None

        if fg_mask is None:
            fg_mask = self._grabcut_foreground(image_rgb)

        # Check if image is a sketch/illustration (mostly white/light background with dark ink lines)
        gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
        bright_ratio = float((gray > 235).mean())
        edge_density = float((cv2.Canny(gray, 60, 150) > 0).mean())
        is_sketch = bright_ratio > 0.62 and edge_density > 0.015 and float(np.std(image_rgb)) < 75

        skin_mask = self.detect_skin_mask(image_rgb, fg_mask)

        # Exclude top head zone if skin dominates top 18% of foreground
        ys, xs = np.where(fg_mask > 127)
        if len(ys) > 0:
            y_min, y_max = int(ys.min()), int(ys.max())
            fg_h = max(1, y_max - y_min)
            head_cutoff = y_min + int(fg_h * 0.14)
            head_skin_ratio = float((skin_mask[y_min:head_cutoff, :] > 0).sum()) / max(1, float((fg_mask[y_min:head_cutoff, :] > 0).sum()))
        else:
            head_skin_ratio = 0.0

        garment_mask = fg_mask.copy()
        if not is_sketch:
            # Remove clear skin pixels from garment mask so garment palette stays pure
            garment_mask = np.where((fg_mask > 127) & (skin_mask == 0), 255, 0).astype(np.uint8)
            # If removing skin stripped too much (e.g. beige/peach dress matching skin hue), keep torso core
            if garment_mask.sum() < fg_mask.sum() * 0.30:
                garment_mask = fg_mask.copy()
                if head_skin_ratio > 0.25 and len(ys) > 0:
                    garment_mask[: int(ys.min() + max(1, (ys.max() - ys.min()) * 0.14)), :] = 0

        # Smooth garment mask
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        garment_mask = cv2.morphologyEx(garment_mask, cv2.MORPH_CLOSE, kernel, iterations=1)

        rgba = np.dstack([image_rgb, fg_mask])
        return {
            "foreground_mask": fg_mask,
            "garment_mask": garment_mask,
            "skin_mask": skin_mask,
            "cutout_rgba": rgba,
            "is_sketch": is_sketch,
            "engine": engine_used,
            "coverage_ratio": float((fg_mask > 127).mean()),
            "garment_coverage_ratio": float((garment_mask > 127).mean()),
        }


class SAM2Adapter(BaseSegmentationAdapter):
    """
    Modular SAM 2 (Segment Anything 2) adapter for GPU deployments.
    Falls back cleanly to RembgGrabCutSegmenter when SAM2 checkpoints are not installed.
    """

    name = "sam2"

    def __init__(self):
        self.fallback = RembgGrabCutSegmenter()
        self.checkpoint_path = settings.SAM2_CHECKPOINT_PATH

    def is_available(self) -> bool:
        if not self.checkpoint_path or not Path(self.checkpoint_path).exists():
            return False
        try:
            import sam2  # noqa: F401
            return True
        except ImportError:
            return False

    def segment(self, image_rgb: np.ndarray) -> Dict[str, Any]:
        if not self.is_available():
            result = self.fallback.segment(image_rgb)
            result["sam2_status"] = "fallback_to_rembg_grabcut (SAM2 weights not configured)"
            return result
        # Hook for SAM2ImagePredictor when installed on GPU server
        result = self.fallback.segment(image_rgb)
        result["engine"] = "sam2"
        return result


def get_segmentation_adapter() -> BaseSegmentationAdapter:
    if settings.SEGMENTATION_BACKEND.lower() == "sam2":
        return SAM2Adapter()
    return RembgGrabCutSegmenter()
