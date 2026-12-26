from typing import Any, Dict, List
import cv2
import numpy as np
from app.ai_models import BasePoseAdapter


class CVPoseEstimator(BasePoseAdapter):
    """
    Human detection, pose estimation, visible/occluded body region assessment,
    and multi-person / garment-only / half-body / low-light diagnostics.
    Uses MediaPipe Pose when installed; seamlessly uses OpenCV HOG + skin/contour
    anatomical landmark estimation otherwise.
    """

    name = "cv_landmark"

    def __init__(self):
        self._hog = None
        if hasattr(cv2, "HOGDescriptor"):
            try:
                self._hog = cv2.HOGDescriptor()
                self._hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            except Exception:
                self._hog = None
        self._mp_pose = None
        try:
            import mediapipe as mp
            self._mp_pose = mp.solutions.pose
        except Exception:
            self._mp_pose = None

    def _detect_people_count(self, image_rgb: np.ndarray, fg_mask: np.ndarray) -> int:
        # Check connected major vertical components in foreground
        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(fg_mask, connectivity=8)
        h, w = fg_mask.shape
        min_area = h * w * 0.035
        tall_components = 0
        for idx in range(1, num_labels):
            area = stats[idx, cv2.CC_STAT_AREA]
            ch = stats[idx, cv2.CC_STAT_HEIGHT]
            if area > min_area and ch > h * 0.25:
                tall_components += 1

        hog_count = 0
        if self._hog is not None:
            scale = min(1.0, 640.0 / max(h, w))
            resized = cv2.resize(image_rgb, (max(64, int(w * scale)), max(64, int(h * scale))))
            try:
                _, weights = self._hog.detectMultiScale(
                    cv2.cvtColor(resized, cv2.COLOR_RGB2BGR),
                    winStride=(8, 8),
                    padding=(8, 8),
                    scale=1.06,
                )
                hog_count = int(sum(1 for wt in (weights if len(weights) else []) if float(wt) > 0.55))
            except Exception:
                hog_count = 0

        return max(tall_components, hog_count)

    def estimate_pose(
        self,
        image_rgb: np.ndarray,
        foreground_mask: np.ndarray,
        skin_mask: np.ndarray | None = None,
        is_sketch: bool = False,
    ) -> Dict[str, Any]:
        h, w = image_rgb.shape[:2]
        if skin_mask is None:
            skin_mask = np.zeros((h, w), dtype=np.uint8)

        # Optional MediaPipe 33-landmark neural pose estimation
        if self._mp_pose is not None and not is_sketch:
            try:
                with self._mp_pose.Pose(static_image_mode=True, model_complexity=1) as pose:
                    res = pose.process(image_rgb)
                    if res.pose_landmarks:
                        lm = res.pose_landmarks.landmark
                        def pt(idx: int) -> Dict[str, float]:
                            return {
                                "x": round(float(lm[idx].x), 4),
                                "y": round(float(lm[idx].y), 4),
                                "z": round(float(lm[idx].z), 4),
                                "visibility": round(float(lm[idx].visibility), 3),
                            }
                        landmarks = {
                            "head": pt(0),
                            "left_shoulder": pt(11),
                            "right_shoulder": pt(12),
                            "left_elbow": pt(13),
                            "right_elbow": pt(14),
                            "left_wrist": pt(15),
                            "right_wrist": pt(16),
                            "left_hip": pt(23),
                            "right_hip": pt(24),
                            "left_knee": pt(25),
                            "right_knee": pt(26),
                            "left_ankle": pt(27),
                            "right_ankle": pt(28),
                        }
                        # Derive neck and waist
                        landmarks["neck"] = {
                            "x": round((landmarks["left_shoulder"]["x"] + landmarks["right_shoulder"]["x"]) / 2, 4),
                            "y": round((landmarks["head"]["y"] + landmarks["left_shoulder"]["y"]) / 2, 4),
                            "visibility": 0.9,
                        }
                        landmarks["waist_center"] = {
                            "x": round((landmarks["left_hip"]["x"] + landmarks["right_hip"]["x"]) / 2, 4),
                            "y": round(
                                0.42 * ((landmarks["left_shoulder"]["y"] + landmarks["right_shoulder"]["y"]) / 2)
                                + 0.58 * ((landmarks["left_hip"]["y"] + landmarks["right_hip"]["y"]) / 2),
                                4,
                            ),
                            "visibility": 0.9,
                        }
                        sh_dx = abs(landmarks["left_shoulder"]["x"] - landmarks["right_shoulder"]["x"])
                        orientation = "front" if sh_dx > 0.14 else ("three_quarter" if sh_dx > 0.08 else "side")
                        visible = [k for k, v in landmarks.items() if v.get("visibility", 0) > 0.45]
                        occluded = [k for k, v in landmarks.items() if v.get("visibility", 0) <= 0.45]
                        return {
                            "engine": "mediapipe_pose",
                            "human_present": True,
                            "num_people": max(1, self._detect_people_count(image_rgb, foreground_mask)),
                            "pose_label": "standing" if orientation == "front" else f"{orientation}_standing",
                            "orientation": orientation,
                            "body_framing": "full_body" if landmarks["left_ankle"]["visibility"] > 0.4 else "half_body",
                            "landmarks": landmarks,
                            "visible_regions": visible,
                            "occluded_regions": occluded,
                        }
            except Exception:
                pass

        # Pure CV anatomical landmark estimation from foreground + skin mask
        ys, xs = np.where(foreground_mask > 127)
        if len(ys) == 0:
            return {
                "engine": "cv_contour_fallback",
                "human_present": False,
                "num_people": 0,
                "pose_label": "none",
                "orientation": "unknown",
                "body_framing": "unknown",
                "landmarks": {},
                "visible_regions": [],
                "occluded_regions": ["entire_body"],
            }

        y_min, y_max = int(ys.min()), int(ys.max())
        x_min, x_max = int(xs.min()), int(xs.max())
        fg_h = max(1, y_max - y_min)
        fg_w = max(1, x_max - x_min)
        cx = float(np.median(xs)) / w

        # Check head/face presence via skin pixels in top 20% of foreground
        top_band_y = y_min + int(fg_h * 0.20)
        top_skin_pixels = int((skin_mask[y_min:top_band_y, :] > 127).sum())
        top_fg_pixels = int((foreground_mask[y_min:top_band_y, :] > 127).sum())
        top_skin_ratio = top_skin_pixels / max(1, top_fg_pixels)

        # Check aspect ratio & leg gap to distinguish full-body, half-body, and garment-only product photo
        aspect_ratio = fg_h / max(1.0, float(fg_w))
        num_people = self._detect_people_count(image_rgb, foreground_mask)

        # Check if garment-only product photo (no head skin and top starts wide/flat or cropped at collar)
        # In a garment-only flat-lay/mannequin-neck shot, top 12% width is shoulder/collar width with low skin
        row_widths: List[float] = []
        for frac in np.linspace(0.05, 0.95, 20):
            ry = min(h - 1, max(0, int(y_min + frac * fg_h)))
            row_xs = np.where(foreground_mask[ry, :] > 127)[0]
            row_widths.append(float(row_xs.max() - row_xs.min()) / w if len(row_xs) else 0.0)

        head_width = row_widths[1] if len(row_widths) > 1 else 0.1
        shoulder_width = row_widths[4] if len(row_widths) > 4 else 0.25
        has_distinct_head = (head_width < shoulder_width * 0.68 and top_skin_ratio > 0.10) or (is_sketch and head_width < shoulder_width * 0.65)
        human_present = has_distinct_head or (top_skin_ratio > 0.14) or (num_people >= 1 and aspect_ratio > 1.7 and top_skin_ratio > 0.05)

        if not human_present:
            body_framing = "garment_only"
            num_people = 0
        elif y_max > h * 0.88 and aspect_ratio < 1.55:
            body_framing = "half_body"
        else:
            body_framing = "full_body" if fg_h > h * 0.58 else "half_body"

        # Orientation estimation from foreground symmetry around cx
        cx_px = int(cx * w)
        left_half = (foreground_mask[y_min:y_max, max(0, x_min):cx_px] > 127).sum()
        right_half = (foreground_mask[y_min:y_max, cx_px:min(w, x_max)] > 127).sum()
        sym_ratio = min(left_half, right_half) / max(1.0, float(max(left_half, right_half)))
        if fg_w / max(1.0, float(fg_h)) < 0.26:
            orientation = "side"
        elif sym_ratio < 0.68:
            orientation = "three_quarter"
        else:
            orientation = "front"

        # Compute anatomical landmarks normalized to [0, 1]
        y_top_n = y_min / h
        h_n = fg_h / h
        sh_half = min(0.20, max(0.08, (shoulder_width * 0.45)))

        # Detect arm extension (pose label)
        mid_row_w = row_widths[8] if len(row_widths) > 8 else 0.25
        pose_label = "standing"
        if mid_row_w > shoulder_width * 1.15:
            pose_label = "editorial"
        elif orientation == "side":
            pose_label = "side"
        elif orientation == "three_quarter":
            pose_label = "three_quarter"

        def mk(x: float, y: float, vis: float = 0.85) -> Dict[str, float]:
            return {"x": round(float(np.clip(x, 0.0, 1.0)), 4), "y": round(float(np.clip(y, 0.0, 1.0)), 4), "visibility": vis}

        full_vis = 0.85 if body_framing == "full_body" else 0.25
        sh_y = y_top_n + (0.17 if human_present else 0.06) * h_n
        hip_y = y_top_n + (0.50 if body_framing == "full_body" else 0.78) * h_n
        waist_y = y_top_n + (0.38 if body_framing == "full_body" else 0.58) * h_n

        landmarks = {
            "head": mk(cx, y_top_n + 0.06 * h_n, 0.9 if human_present else 0.0),
            "neck": mk(cx, y_top_n + 0.13 * h_n, 0.85 if human_present else 0.3),
            "left_shoulder": mk(cx + sh_half, sh_y, 0.9),
            "right_shoulder": mk(cx - sh_half, sh_y, 0.9),
            "left_elbow": mk(cx + sh_half * 1.18, sh_y + 0.14 * h_n, 0.75),
            "right_elbow": mk(cx - sh_half * 1.18, sh_y + 0.14 * h_n, 0.75),
            "left_wrist": mk(cx + sh_half * 1.25, sh_y + 0.28 * h_n, 0.7),
            "right_wrist": mk(cx - sh_half * 1.25, sh_y + 0.28 * h_n, 0.7),
            "waist_center": mk(cx, waist_y, 0.85),
            "left_hip": mk(cx + sh_half * 0.78, hip_y, 0.8),
            "right_hip": mk(cx - sh_half * 0.78, hip_y, 0.8),
            "left_knee": mk(cx + sh_half * 0.62, y_top_n + 0.72 * h_n, full_vis),
            "right_knee": mk(cx - sh_half * 0.62, y_top_n + 0.72 * h_n, full_vis),
            "left_ankle": mk(cx + sh_half * 0.55, y_top_n + 0.93 * h_n, full_vis),
            "right_ankle": mk(cx - sh_half * 0.55, y_top_n + 0.93 * h_n, full_vis),
        }

        visible_regions = [k for k, v in landmarks.items() if v["visibility"] >= 0.5]
        occluded_regions = ["back_surface"] + [k for k, v in landmarks.items() if v["visibility"] < 0.5]

        return {
            "engine": "cv_landmark_estimator",
            "human_present": bool(human_present),
            "num_people": int(num_people),
            "pose_label": pose_label,
            "orientation": orientation,
            "body_framing": body_framing,
            "landmarks": landmarks,
            "visible_regions": visible_regions,
            "occluded_regions": occluded_regions,
            "foreground_bbox": [x_min, y_min, x_max, y_max],
        }


def get_pose_adapter() -> CVPoseEstimator:
    return CVPoseEstimator()
